"""Linking a clinic's walk-in record to a patient's app account — only through an invite the clinic sends.

A mobile number typed at sign-up is never verified, so records are never linked by phone: otherwise anyone who
knew a patient's number could sign up with it and read their notes and prescriptions. The clinic shares a signed
invite link (on WhatsApp or SMS); whoever opens it and signs in gets that record. It works once: linking merges the
walk-in record into the account's own record and removes it, so the link stops working.
"""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base
from app.models.patient import ClinicPatient, Patient

INVITE_DAYS = 14
_TYP = "patient_invite"


def invite_token(patient_id: uuid.UUID, clinic_id: uuid.UUID) -> tuple[str, datetime]:
    s = get_settings()
    expires = datetime.now(UTC) + timedelta(days=INVITE_DAYS)
    token = jwt.encode({"sub": str(patient_id), "clinic": str(clinic_id), "exp": expires, "typ": _TYP}, s.jwt_secret, algorithm=s.jwt_algorithm)
    return token, expires


def read_invite(db: Session, token: str) -> tuple[Patient, uuid.UUID]:
    """The walk-in record an invite is for, and the inviting clinic. 410 once used or expired."""
    s = get_settings()
    try:
        data = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        if data.get("typ") != _TYP:
            raise jwt.InvalidTokenError("wrong type")
        patient_id, clinic_id = uuid.UUID(data["sub"]), uuid.UUID(data["clinic"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_410_GONE, "This invite has expired. Ask your clinic to send a new one.") from None
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This invite link isn't valid. Check you copied all of it.") from None
    patient = db.get(Patient, patient_id)
    if patient is None or patient.user_id is not None:
        raise HTTPException(status.HTTP_410_GONE, "This invite has already been used. Sign in to see your records.")
    return patient, clinic_id


def _patient_refs():
    """Every (table, column) that points at patients.id."""
    for table in Base.metadata.sorted_tables:
        for col in table.columns:
            if any(fk.column.table.name == "patients" for fk in col.foreign_keys):
                yield table, col


def merge_into(db: Session, walk_in: Patient, target: Patient) -> None:
    """Move everything recorded against the walk-in record onto the account's record, then remove the walk-in."""
    # One file per clinic: refuse rather than silently mix two files at the same clinic.
    clash = db.scalar(
        select(func.count()).select_from(ClinicPatient)
        .where(ClinicPatient.patient_id == walk_in.id)
        .where(ClinicPatient.clinic_id.in_(select(ClinicPatient.clinic_id).where(ClinicPatient.patient_id == target.id)))
    )
    if clash:
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a file at this clinic. Ask the clinic to combine the two.")
    for table, col in _patient_refs():
        if table.name == "patients":
            continue
        # Per-day rows (check-ins, WhatsApp sessions) can't be on both records for the same day; the account's wins.
        day_unique = any(c.__class__.__name__ == "UniqueConstraint" and set(c.columns.keys()) == {col.name, "day"} for c in table.constraints)
        if day_unique:
            taken = select(table.c.day).where(col == target.id)
            db.execute(delete(table).where(col == walk_in.id, table.c.day.in_(taken)))
        if table.name == "consents":
            # One active consent per purpose: keep the account's own.
            mine = select(table.c.purpose).where(col == target.id, table.c.withdrawn_at.is_(None))
            db.execute(delete(table).where(col == walk_in.id, table.c.withdrawn_at.is_(None), table.c.purpose.in_(mine)))
        db.execute(update(table).where(col == walk_in.id).values({col.name: target.id}))
    for field in ("date_of_birth", "sex", "city", "phone"):
        if getattr(target, field) is None and getattr(walk_in, field) is not None:
            setattr(target, field, getattr(walk_in, field))
    target.points_balance += walk_in.points_balance
    db.flush()
    db.delete(walk_in)
    db.flush()
