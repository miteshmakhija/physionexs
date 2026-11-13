"""Clinic billing & invoices (owner only — staff don't see billing)."""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import DB, CurrentUser, require_clinic_member
from app.models.billing import Invoice, InvoiceItem, InvoiceStatus, PackageSession, PatientPackage, Payment, PaymentStatus, PriceItem
from app.models.clinic import Branch, Clinic, ClinicMember, MembershipRole
from app.models.patient import ClinicPatient, Patient
from app.models.user import User
from app.schemas.business import BillingSummary, InvoiceIn, InvoiceLineOut, InvoiceListItem, InvoiceOut, InvoicePage, PackageOut, PackageUseIn, PackageUseOut, PayIn, PriceItemIn, PriceItemOut
from app.services import audit
from app.services.billing import Line, create_invoice, mark_paid
from app.services.clinical import age_of, clinic_patient_or_404
from app.services.scope import branch_scope, check_branch

router = APIRouter(prefix="/clinic/invoices", tags=["billing"])

Owner = Annotated[ClinicMember, Depends(require_clinic_member(MembershipRole.OWNER))]
# Any team member can view and print an invoice (within their branch); creating, collecting and voiding stay with the owner.
Member = Annotated[ClinicMember, Depends(require_clinic_member())]
TZ = ZoneInfo("Asia/Kolkata")


def _local_midnight(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time(), TZ)


def summary(db: Session, clinic_id: uuid.UUID) -> BillingSummary:
    today = datetime.now(TZ).date()
    month_start = today.replace(day=1)
    prev_start = (month_start - timedelta(days=1)).replace(day=1)
    paid = select(func.coalesce(func.sum(Invoice.total_paise), 0)).where(Invoice.clinic_id == clinic_id, Invoice.status == InvoiceStatus.PAID)
    count = select(func.count()).select_from(Invoice).where(Invoice.clinic_id == clinic_id)
    return BillingSummary(
        collected_today_paise=db.scalar(paid.where(Invoice.paid_at >= _local_midnight(today))) or 0,
        collected_today_count=db.scalar(count.where(Invoice.status == InvoiceStatus.PAID, Invoice.paid_at >= _local_midnight(today))) or 0,
        outstanding_paise=db.scalar(select(func.coalesce(func.sum(Invoice.total_paise), 0)).where(Invoice.clinic_id == clinic_id, Invoice.status == InvoiceStatus.DUE)) or 0,
        outstanding_count=db.scalar(count.where(Invoice.status == InvoiceStatus.DUE)) or 0,
        month_paise=db.scalar(paid.where(Invoice.paid_at >= _local_midnight(month_start))) or 0,
        prev_month_paise=db.scalar(paid.where(Invoice.paid_at >= _local_midnight(prev_start), Invoice.paid_at < _local_midnight(month_start))) or 0,
    )


def _list_item(db: Session, inv: Invoice, patient_name: str) -> InvoiceListItem:
    first = db.scalar(select(InvoiceItem.description).where(InvoiceItem.invoice_id == inv.id).limit(1))
    n = db.scalar(select(func.count()).select_from(InvoiceItem).where(InvoiceItem.invoice_id == inv.id, InvoiceItem.amount_paise > 0)) or 0
    return InvoiceListItem(
        id=inv.id, number=inv.number, patient_name=patient_name, clinic_patient_id=inv.clinic_patient_id,
        service=(first or "—") + (f" +{n - 1} more" if n > 1 else ""), issued_on=inv.issued_on, due_on=inv.due_on,
        total_paise=inv.total_paise, status=inv.status, paid_via=inv.paid_via, paid_at=inv.paid_at, from_app=inv.appointment_id is not None,
    )


@router.get("", response_model=InvoicePage)
def list_invoices(
    member: Owner,
    db: DB,
    status_: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=80)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    stmt = (
        select(Invoice, Patient.full_name)
        .join(ClinicPatient, ClinicPatient.id == Invoice.clinic_patient_id)
        .join(Patient, Patient.id == ClinicPatient.patient_id)
        .where(Invoice.clinic_id == member.clinic_id)
    )
    if status_:
        stmt = stmt.where(Invoice.status == status_)
    if q:
        stmt = stmt.where(or_(Patient.full_name.ilike(f"%{q}%"), Invoice.number.ilike(f"%{q}%")))
    rows = db.execute(stmt.order_by(Invoice.created_at.desc()).limit(limit).offset(offset)).all()
    return InvoicePage(summary=summary(db, member.clinic_id), items=[_list_item(db, inv, name) for inv, name in rows])


@router.post("", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED)
def new_invoice(body: InvoiceIn, member: Owner, user: CurrentUser, db: DB, request: Request) -> InvoiceOut:
    clinic_patient_or_404(db, member, body.clinic_patient_id)
    if body.branch_id and db.scalar(select(Branch.clinic_id).where(Branch.id == body.branch_id)) != member.clinic_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown branch")
    # Attribute revenue to a branch: the one given, else the creator's, else the clinic's first.
    branch_id = body.branch_id or member.branch_id or db.scalar(
        select(Branch.id).where(Branch.clinic_id == member.clinic_id, Branch.is_active.is_(True)).order_by(Branch.created_at).limit(1)
    )
    inv = create_invoice(
        db, clinic_id=member.clinic_id, branch_id=branch_id, clinic_patient_id=body.clinic_patient_id,
        lines=[Line(**i.model_dump()) for i in body.items], due_on=body.due_on, notes=body.notes, created_by=user.id, paid_via=body.paid_via,
    )
    audit.record(db, action="create", entity="invoice", entity_id=inv.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=f"{inv.number} · ₹{inv.total_paise / 100:.0f}", request=request)
    db.commit()
    return invoice_out(db, inv)


@router.get("/patient/{cp_id}", response_model=list[InvoiceListItem])
def patient_invoices(cp_id: uuid.UUID, member: Member, db: DB) -> list[InvoiceListItem]:
    """A patient's invoices for their file, so the front desk can reprint a slip."""
    cp = clinic_patient_or_404(db, member, cp_id)
    stmt = select(Invoice).where(Invoice.clinic_patient_id == cp.id)
    if scope := branch_scope(member):
        stmt = stmt.where(Invoice.branch_id == scope)
    name = db.get(Patient, cp.patient_id).full_name
    return [_list_item(db, inv, name) for inv in db.scalars(stmt.order_by(Invoice.created_at.desc()))]


@router.get("/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: uuid.UUID, member: Member, db: DB) -> InvoiceOut:
    inv = _own(db, member.clinic_id, invoice_id)
    check_branch(member, inv.branch_id)
    return invoice_out(db, inv)


@router.post("/{invoice_id}/pay", response_model=InvoiceOut)
def pay_invoice(invoice_id: uuid.UUID, body: PayIn, member: Member, user: CurrentUser, db: DB, request: Request) -> InvoiceOut:
    """Record payment at the desk. Any team member can collect for their branch (e.g. pay-at-clinic bookings)."""
    inv = _own(db, member.clinic_id, invoice_id)
    check_branch(member, inv.branch_id)
    if inv.status != InvoiceStatus.DUE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Invoice is {inv.status.value}")
    mark_paid(inv, body.method)
    payment = db.get(Payment, inv.payment_id) if inv.payment_id else None
    if payment and payment.status != PaymentStatus.PAID:
        # A pay-at-clinic booking: its payment is now settled too, so the schedule shows it as paid.
        payment.status, payment.paid_at, payment.method = PaymentStatus.PAID, inv.paid_at, body.method
    audit.record(db, action="payment", entity="invoice", entity_id=inv.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=f"{inv.number} paid via {body.method}", request=request)
    db.commit()
    return invoice_out(db, inv)


@router.post("/{invoice_id}/void", response_model=InvoiceOut)
def void_invoice(invoice_id: uuid.UUID, member: Owner, user: CurrentUser, db: DB, request: Request) -> InvoiceOut:
    inv = _own(db, member.clinic_id, invoice_id)
    if inv.appointment_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "App booking invoices are voided by cancelling the appointment")
    inv.status = InvoiceStatus.VOID
    for pkg in db.scalars(select(PatientPackage).where(PatientPackage.invoice_id == inv.id)):
        pkg.is_void = True
    audit.record(db, action="void", entity="invoice", entity_id=inv.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=inv.number, request=request)
    db.commit()
    return invoice_out(db, inv)


def _own(db: Session, clinic_id: uuid.UUID, invoice_id: uuid.UUID) -> Invoice:
    inv = db.get(Invoice, invoice_id)
    if inv is None or inv.clinic_id != clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invoice not found")
    return inv


def invoice_out(db: Session, inv: Invoice) -> InvoiceOut:
    cp = db.get(ClinicPatient, inv.clinic_patient_id)
    patient = db.get(Patient, cp.patient_id)
    clinic = db.get(Clinic, inv.clinic_id)
    branch = db.get(Branch, inv.branch_id) if inv.branch_id else db.scalar(select(Branch).where(Branch.clinic_id == clinic.id).order_by(Branch.created_at).limit(1))
    items = db.scalars(select(InvoiceItem).where(InvoiceItem.invoice_id == inv.id))
    base = _list_item(db, inv, patient.full_name)
    return InvoiceOut(
        **base.model_dump(),
        subtotal_paise=inv.subtotal_paise, tax_paise=inv.tax_paise, notes=inv.notes,
        items=[InvoiceLineOut(description=i.description, detail=i.detail, quantity=i.quantity, rate_paise=i.rate_paise, amount_paise=i.amount_paise, sessions=i.sessions) for i in items],
        patient={"name": patient.full_name, "phone": patient.phone, "age": age_of(patient.date_of_birth), "sex": patient.sex.value if patient.sex else None},
        clinic={
            "name": clinic.name, "logo_url": clinic.logo_url, "phone": clinic.phone, "email": clinic.email, "gstin": clinic.gstin,
            "address": clinic.address or (", ".join(x for x in [branch.address, branch.area, branch.city] if x) if branch else None),
        },
    )


# Patients see their own invoices.
me_router = APIRouter(prefix="/me/invoices", tags=["billing"])


@me_router.get("", response_model=list[InvoiceListItem])
def my_invoices(user: CurrentUser, db: DB) -> list[InvoiceListItem]:
    rows = db.execute(
        select(Invoice, Patient.full_name)
        .join(ClinicPatient, ClinicPatient.id == Invoice.clinic_patient_id)
        .join(Patient, Patient.id == ClinicPatient.patient_id)
        .where(Patient.user_id == user.id, Invoice.status != InvoiceStatus.VOID)
        .order_by(Invoice.created_at.desc())
        .limit(100)
    ).all()
    return [_list_item(db, inv, name) for inv, name in rows]


@me_router.get("/{invoice_id}", response_model=InvoiceOut)
def my_invoice(invoice_id: uuid.UUID, user: CurrentUser, db: DB) -> InvoiceOut:
    inv = db.get(Invoice, invoice_id)
    owner = db.scalar(select(Patient.user_id).join(ClinicPatient, ClinicPatient.patient_id == Patient.id).where(ClinicPatient.id == inv.clinic_patient_id)) if inv else None
    if inv is None or owner != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Invoice not found")
    return invoice_out(db, inv)



# The clinic's price list: saved services and packages to pick from when billing.
prices_router = APIRouter(prefix="/clinic/price-list", tags=["billing"])
MAX_PRICE_ITEMS = 100


def _price_out(p: PriceItem) -> PriceItemOut:
    return PriceItemOut(id=p.id, name=p.name, detail=p.detail, rate_paise=p.rate_paise, sessions=p.sessions)


def _own_price(db: Session, clinic_id: uuid.UUID, item_id: uuid.UUID) -> PriceItem:
    p = db.get(PriceItem, item_id)
    if p is None or p.clinic_id != clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Price list item not found")
    return p


@prices_router.get("", response_model=list[PriceItemOut])
def list_prices(member: Owner, db: DB) -> list[PriceItemOut]:
    rows = db.scalars(select(PriceItem).where(PriceItem.clinic_id == member.clinic_id).order_by(PriceItem.name))
    return [_price_out(p) for p in rows]


@prices_router.post("", response_model=PriceItemOut, status_code=status.HTTP_201_CREATED)
def add_price(body: PriceItemIn, member: Owner, user: CurrentUser, db: DB, request: Request) -> PriceItemOut:
    if (db.scalar(select(func.count()).select_from(PriceItem).where(PriceItem.clinic_id == member.clinic_id)) or 0) >= MAX_PRICE_ITEMS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"A price list can hold up to {MAX_PRICE_ITEMS} items")
    p = PriceItem(clinic_id=member.clinic_id, **body.model_dump())
    db.add(p)
    db.flush()
    audit.record(db, action="create", entity="price_item", entity_id=p.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=f"{p.name} · ₹{p.rate_paise / 100:.0f}", request=request)
    db.commit()
    return _price_out(p)


@prices_router.put("/{item_id}", response_model=PriceItemOut)
def update_price(item_id: uuid.UUID, body: PriceItemIn, member: Owner, user: CurrentUser, db: DB, request: Request) -> PriceItemOut:
    p = _own_price(db, member.clinic_id, item_id)
    for field, value in body.model_dump().items():
        setattr(p, field, value)
    audit.record(db, action="update", entity="price_item", entity_id=p.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=f"{p.name} · ₹{p.rate_paise / 100:.0f}", request=request)
    db.commit()
    return _price_out(p)


@prices_router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_price(item_id: uuid.UUID, member: Owner, user: CurrentUser, db: DB, request: Request) -> None:
    """Remove from the list. Past invoices keep their own copy of the line."""
    p = _own_price(db, member.clinic_id, item_id)
    audit.record(db, action="delete", entity="price_item", entity_id=p.id, actor_user_id=user.id, clinic_id=member.clinic_id, summary=p.name, request=request)
    db.delete(p)
    db.commit()


# Packages: sessions a patient paid for up front. Anyone at the desk marks a session used (within their branch).
packages_router = APIRouter(prefix="/clinic/packages", tags=["billing"])


def _package_out(db: Session, pkg: PatientPackage) -> PackageOut:
    inv = db.get(Invoice, pkg.invoice_id) if pkg.invoice_id else None
    rows = db.execute(
        select(PackageSession, User.full_name).outerjoin(User, User.id == PackageSession.recorded_by)
        .where(PackageSession.package_id == pkg.id).order_by(PackageSession.used_at)
    ).all()
    return PackageOut(
        id=pkg.id, name=pkg.name, sessions_total=pkg.sessions_total, sessions_used=len(rows), invoice_id=pkg.invoice_id,
        invoice_number=inv.number if inv else None, invoice_status=inv.status if inv else None, is_void=pkg.is_void, created_at=pkg.created_at,
        uses=[PackageUseOut(id=u.id, used_at=u.used_at, by=name, note=u.note) for u, name in rows],
    )


def _own_package(db: Session, member: ClinicMember, package_id: uuid.UUID) -> PatientPackage:
    pkg = db.get(PatientPackage, package_id)
    if pkg is None or pkg.clinic_id != member.clinic_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Package not found")
    clinic_patient_or_404(db, member, pkg.clinic_patient_id)  # branch staff see only their branch's patients
    return pkg


@packages_router.get("/patient/{cp_id}", response_model=list[PackageOut])
def patient_packages(cp_id: uuid.UUID, member: Member, db: DB) -> list[PackageOut]:
    cp = clinic_patient_or_404(db, member, cp_id)
    rows = db.scalars(select(PatientPackage).where(PatientPackage.clinic_patient_id == cp.id).order_by(PatientPackage.created_at.desc()))
    return [_package_out(db, p) for p in rows]


@packages_router.post("/{package_id}/use", response_model=PackageOut)
def use_session(package_id: uuid.UUID, body: PackageUseIn, member: Member, user: CurrentUser, db: DB, request: Request) -> PackageOut:
    pkg = _own_package(db, member, package_id)
    db.execute(select(PatientPackage.id).where(PatientPackage.id == pkg.id).with_for_update())  # two clicks can't both take the last session
    if pkg.is_void:
        raise HTTPException(status.HTTP_409_CONFLICT, "This package's invoice was voided")
    used = db.scalar(select(func.count()).select_from(PackageSession).where(PackageSession.package_id == pkg.id)) or 0
    if used >= pkg.sessions_total:
        raise HTTPException(status.HTTP_409_CONFLICT, f"All {pkg.sessions_total} sessions are used")
    db.add(PackageSession(package_id=pkg.id, used_at=datetime.now(TZ), recorded_by=user.id, note=body.note))
    audit.record(db, action="update", entity="patient_package", entity_id=pkg.id, actor_user_id=user.id, clinic_id=member.clinic_id,
                 summary=f"{pkg.name}: session {used + 1} of {pkg.sessions_total} used", request=request)
    db.commit()
    return _package_out(db, pkg)


@packages_router.delete("/{package_id}/uses/{use_id}", response_model=PackageOut)
def undo_session(package_id: uuid.UUID, use_id: uuid.UUID, member: Member, user: CurrentUser, db: DB, request: Request) -> PackageOut:
    """Undo a session marked by mistake."""
    pkg = _own_package(db, member, package_id)
    use = db.get(PackageSession, use_id)
    if use is None or use.package_id != pkg.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found")
    db.delete(use)
    audit.record(db, action="delete", entity="patient_package", entity_id=pkg.id, actor_user_id=user.id, clinic_id=member.clinic_id,
                 summary=f"{pkg.name}: session from {use.used_at.astimezone(TZ):%d %b} undone", request=request)
    db.commit()
    return _package_out(db, pkg)
