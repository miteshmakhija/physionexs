"""Super Admin safeguards: suspending a clinic locks out its team and stops bookings, sensitive actions need a fresh 2FA
code (used once), actions only reach the list they came from, deactivation needs a reason, and patient contact details
are masked until revealed (audited). Also: a rejected physio can resubmit.

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import uuid
from datetime import time

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.core.security import create_access_token, hash_password, new_totp_secret
    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Branch, Clinic, ClinicMember, Patient, User
    from app.models.clinic import MembershipRole, PhysioProfile, VerificationStatus
    from app.models.scheduling import Availability
    from app.models.user import UserRole
    from app.services import email

    mails: list[tuple] = []
    monkeypatch.setattr(email, "send_email", lambda to, subject, text, html=None, reply_to=None: mails.append((to, subject, text)))
    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    admin = User(full_name="PNX TEST Admin", email=f"pnx-adm-{tag}@test.physionexs.com", role=UserRole.SUPER_ADMIN,
                 totp_secret=new_totp_secret(), totp_enabled=True)
    other_admin = User(full_name="PNX TEST Admin Two", email=f"pnx-adm2-{tag}@test.physionexs.com", role=UserRole.SUPER_ADMIN)
    owner = User(full_name="PNX TEST Owner", email=f"pnx-adm-owner-{tag}@test.physionexs.com", password_hash=hash_password("owner-pass-1"), role=UserRole.PHYSIO)
    patient = User(full_name="PNX TEST Patient", email=f"pnx-adm-pt-{tag}@test.physionexs.com", phone=f"+9198{int(tag, 16) % 10**8:08d}", role=UserRole.PATIENT)
    db.add_all([admin, other_admin, owner, patient])
    db.flush()
    db.add(Patient(user_id=patient.id, full_name=patient.full_name, phone=patient.phone, email=patient.email))
    clinic = Clinic(name="PNX TEST Suspend Clinic", slug=f"pnx-adm-{tag}", owner_user_id=owner.id)
    db.add(clinic)
    db.flush()
    branch = Branch(clinic_id=clinic.id, name="PNX TEST Branch", city="Pune")
    db.add_all([ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER), branch])
    db.flush()
    db.add(PhysioProfile(user_id=owner.id, registration_no="IAP-PNX-ADM", verification_status=VerificationStatus.APPROVED,
                         offers_in_clinic=True, fee_in_clinic_paise=50000))
    db.add_all([Availability(physio_user_id=owner.id, branch_id=branch.id, weekday=d, start_time=time(9), end_time=time(18)) for d in range(7)])
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    try:
        c = TestClient(app)
        a = {"Authorization": f"Bearer {create_access_token(admin.id, admin.role.value)}"}
        yield c, db, a, admin, other_admin, owner, patient, clinic, mails
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


IP = {"X-Forwarded-For": f"198.51.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}


def _code(user, steps_ahead=0):
    import time as t

    import pyotp

    return pyotp.TOTP(user.totp_secret).at(int(t.time()) + 30 * steps_ahead)


def _stepped_up(c, a, admin, steps_ahead=0):
    r = c.post("/auth/step-up", headers={**a, **IP}, json={"code": _code(admin, steps_ahead)})
    assert r.status_code == 200, r.text
    return {**a, "X-Step-Up": r.json()["token"]}


def test_sensitive_actions_need_a_fresh_code_used_once(env):
    c, _, a, admin, _, _, patient, _, _ = env
    body = {"action": "deactivate", "reason": "PNX test"}
    r = c.post(f"/admin/records/patients/{patient.id}/action", headers=a, json=body)
    assert r.status_code == 403 and r.json()["detail"] == "step_up_required"
    s = _stepped_up(c, a, admin)
    assert c.post("/auth/step-up", headers={**a, **IP}, json={"code": _code(admin)}).status_code == 401  # same code again
    assert c.post(f"/admin/records/patients/{patient.id}/action", headers=s, json=body).status_code == 200
    assert c.post(f"/admin/records/patients/{patient.id}/action", headers={**a, "X-Step-Up": "nonsense"}, json=body).status_code == 403


def test_actions_need_a_reason_and_reach_only_their_own_list(env):
    c, _, a, admin, other_admin, owner, patient, _, mails = env
    s = _stepped_up(c, a, admin)
    r = c.post(f"/admin/records/patients/{patient.id}/action", headers=s, json={"action": "deactivate"})
    assert r.status_code == 422 and "reason" in r.json()["detail"]
    for key, uid in (("patients", other_admin.id), ("staff", other_admin.id), ("physiotherapists", other_admin.id), ("patients", owner.id)):
        assert c.post(f"/admin/records/{key}/{uid}/action", headers=s, json={"action": "deactivate", "reason": "PNX test"}).status_code == 404
    r = c.post(f"/admin/records/patients/{patient.id}/action", headers=s, json={"action": "deactivate", "reason": "Fake bookings"})
    assert r.status_code == 200 and "Fake bookings" in r.json()["summary"]
    assert mails[-1][0] == patient.email and "Fake bookings" in mails[-1][2]


def test_suspending_a_clinic_locks_out_its_team_and_stops_bookings(env):
    c, _, a, admin, _, owner, _, clinic, mails = env
    t = c.post("/auth/login", headers=IP, json={"identifier": owner.email, "password": "owner-pass-1", "intent": "clinic"})
    o = {"Authorization": f"Bearer {t.json()['access_token']}", "X-Clinic-Id": str(clinic.id)}
    assert c.get("/clinic/attendance/me", headers=o).status_code == 200
    assert any(s["available"] for d in c.get(f"/physios/{owner.id}/slots").json() for s in d["slots"])

    s = _stepped_up(c, a, admin)
    assert c.post(f"/admin/records/clinics/{clinic.id}/action", headers=s, json={"action": "deactivate", "reason": "Unpaid for 3 months"}).status_code == 200
    r = c.get("/clinic/attendance/me", headers=o)
    assert r.status_code == 403 and "suspended" in r.json()["detail"]
    assert c.get("/auth/me", headers=o).json()["memberships"] == []
    assert c.post("/auth/refresh", json={"refresh_token": t.json()["refresh_token"]}).status_code == 401  # signed out
    assert not any(s["available"] for d in c.get(f"/physios/{owner.id}/slots").json() for s in d["slots"])
    assert mails[-1][0] == owner.email and "suspended" in mails[-1][1] and "Unpaid" in mails[-1][2]

    assert c.post(f"/admin/records/clinics/{clinic.id}/action", headers=s, json={"action": "activate"}).status_code == 200
    assert c.get("/clinic/attendance/me", headers=o).status_code == 200


def test_patient_contacts_are_masked_and_reveals_are_audited(env):
    from sqlalchemy import select

    from app.models.platform import AuditLog

    c, db, a, admin, _, _, patient, _, _ = env
    page = c.get("/admin/records/patients", headers=a, params={"q": patient.email}).json()
    assert page["masked"] is True
    row = next(r for r in page["rows"] if r["id"] == str(patient.id))
    assert row["email"] != patient.email and "•" in row["email"] and patient.phone not in (row["phone"] or "")
    r = c.post(f"/admin/records/patients/{patient.id}/contact", headers=a)
    assert r.json() == {"phone": patient.phone, "email": patient.email}
    actions = set(db.scalars(select(AuditLog.action).where(AuditLog.actor_user_id == admin.id)))
    assert {"search", "reveal_contact"} <= actions


def test_rejected_physio_can_resubmit(env):
    c, db, a, admin, _, owner, _, clinic, mails = env
    s = _stepped_up(c, a, admin)
    assert c.post(f"/admin/verifications/{owner.id}/reject", headers=s, json={"reason": "Number not on the register"}).status_code == 200
    assert mails[-1][0] == owner.email and "Number not on the register" in mails[-1][2]
    t = c.post("/auth/login", headers=IP, json={"identifier": owner.email, "password": "owner-pass-1", "intent": "clinic"})
    o = {"Authorization": f"Bearer {t.json()['access_token']}", "X-Clinic-Id": str(clinic.id)}
    assert c.get("/clinic/physio-profile", headers=o).json()["rejection_reason"] == "Number not on the register"
    r = c.post("/clinic/verification", headers=o, json={"registration_no": "IAP-PNX-FIXED", "council": "IAP", "qualification": "BPT"})
    assert r.status_code == 201 and r.json()["verification_status"] == "pending" and r.json()["rejection_reason"] is None
    assert c.post("/clinic/verification", headers=o, json={"registration_no": "IAP-PNX-AGAIN", "council": "IAP", "qualification": "BPT"}).status_code == 409
