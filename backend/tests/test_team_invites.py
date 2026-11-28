"""A clinic can't take over someone else's account: adding an existing account sends an invite they must accept, and a
clinic changes sign-in details only on staff accounts it created. Also: the 2FA step after Google sign-in is rate limited.

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.core.security import hash_password
    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Branch, Clinic, ClinicMember, User
    from app.models.clinic import MembershipRole
    from app.models.user import UserRole
    from app.routers import staff

    mails: list[tuple] = []
    monkeypatch.setattr(staff.mailer, "send_email", lambda to, subject, text, html=None, reply_to=None: mails.append((to, subject, text)))
    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    clinics = {}
    for name in ("a", "b"):
        owner = User(full_name=f"PNX TEST Owner {name.upper()}", email=f"pnx-inv-{name}-{tag}@test.physionexs.com",
                     password_hash=hash_password("owner-pass-1"), role=UserRole.PHYSIO)
        db.add(owner)
        db.flush()
        clinic = Clinic(name=f"PNX TEST Clinic {name.upper()}", slug=f"pnx-inv-{name}-{tag}", owner_user_id=owner.id)
        db.add(clinic)
        db.flush()
        db.add(ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER))
        db.add(Branch(clinic_id=clinic.id, name="PNX TEST Branch", city="Pune"))
        clinics[name] = (owner, clinic)
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app), db, clinics, tag, mails
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


IP = {"X-Forwarded-For": f"198.51.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}


def _login(c, email, password, clinic_id=None):
    t = c.post("/auth/login", headers=IP, json={"identifier": email, "password": password, "intent": "clinic"})
    assert t.status_code == 200, t.text
    if t.json()["user"]["must_change_password"]:  # a temporary password only lets them choose their own
        t = c.post("/auth/password/change", headers={**IP, "Authorization": f"Bearer {t.json()['access_token']}"},
                   json={"current_password": password, "new_password": f"{password}-own"})
        assert t.status_code == 200, t.text
    h = {**IP, "Authorization": f"Bearer {t.json()['access_token']}"}
    return {**h, "X-Clinic-Id": str(clinic_id)} if clinic_id else h


def _add_staff(c, owner_headers, email, password="staff-pass-1", **extra):
    return c.post("/clinic/staff", headers=owner_headers, json={"full_name": "PNX TEST Receptionist", "email": email, "password": password, **extra})


def test_another_clinic_cannot_take_over_your_staff(env):
    c, db, clinics, tag, mails = env
    (owner_a, clinic_a), (owner_b, clinic_b) = clinics["a"], clinics["b"]
    a = _login(c, owner_a.email, "owner-pass-1", clinic_a.id)
    b = _login(c, owner_b.email, "owner-pass-1", clinic_b.id)
    email = f"pnx-inv-staff-{tag}@test.physionexs.com"
    assert _add_staff(c, a, email).status_code == 201

    # Clinic B adds the same email: only an invite. Its password is ignored and it can't touch the account.
    r = _add_staff(c, b, email, password="attacker-pass", job_title="Front desk")
    assert r.status_code == 201 and r.json()["invite_pending"] is True and r.json()["is_active"] is False
    invite_id = r.json()["id"]
    assert mails and mails[-1][0] == email and "Clinic B" in mails[-1][1]
    assert c.put(f"/clinic/staff/{invite_id}", headers=b, json={"password": "attacker-pass"}).status_code == 409
    assert c.put(f"/clinic/staff/{invite_id}", headers=b, json={"email": f"pnx-inv-evil-{tag}@test.physionexs.com"}).status_code == 409
    assert c.put(f"/clinic/staff/{invite_id}", headers=b, json={"is_active": True}).status_code == 409
    # The edit form re-sends unchanged details: that's fine, and job details are the clinic's own.
    ok = c.put(f"/clinic/staff/{invite_id}", headers=b, json={"full_name": "PNX TEST Receptionist", "email": email.upper(), "job_title": "Reception"})
    assert ok.status_code == 200 and ok.json()["job_title"] == "Reception"
    assert c.post("/auth/login", headers=IP, json={"identifier": email, "password": "attacker-pass", "intent": "clinic"}).status_code == 401
    # While clinic A can still reset its own staff member's password.
    a_member = next(m for m in c.get("/clinic/staff", headers=a).json() if m["email"] == email)
    assert c.put(f"/clinic/staff/{a_member['id']}", headers=a, json={"password": "staff-pass-2"}).status_code == 200

    # The staff member sees the invite and gets no access to clinic B until they accept.
    s = _login(c, email, "staff-pass-2")
    me = c.get("/auth/me", headers=s).json()
    assert [m["clinic_id"] for m in me["memberships"]] == [str(clinic_a.id)]
    assert [(i["member_id"], i["clinic_name"]) for i in me["clinic_invites"]] == [(invite_id, "PNX TEST Clinic B")]
    assert c.get("/clinic/attendance/me", headers={**s, "X-Clinic-Id": str(clinic_b.id)}).status_code == 403
    me = c.post(f"/auth/clinic-invites/{invite_id}/accept", headers=s).json()
    assert {m["clinic_id"] for m in me["memberships"]} == {str(clinic_a.id), str(clinic_b.id)} and me["clinic_invites"] == []

    # Now they work at two clinics, neither may change their sign-in details.
    assert c.put(f"/clinic/staff/{a_member['id']}", headers=a, json={"password": "staff-pass-3"}).status_code == 409
    assert c.put(f"/clinic/staff/{invite_id}", headers=b, json={"password": "staff-pass-3"}).status_code == 409


def test_declining_an_invite_removes_it(env):
    c, _, clinics, _, _ = env
    (owner_a, clinic_a), (owner_b, clinic_b) = clinics["a"], clinics["b"]
    b = _login(c, owner_b.email, "owner-pass-1", clinic_b.id)
    # A clinic owner added to another clinic: they're invited too, and their own profile is left alone.
    r = _add_staff(c, b, owner_a.email, role="physio", registration_no="IAP-EVIL-1")
    assert r.status_code == 201 and r.json()["invite_pending"] is True
    a = _login(c, owner_a.email, "owner-pass-1")
    assert c.post(f"/auth/clinic-invites/{r.json()['id']}/accept", headers=b).status_code == 404  # not B's invite to accept
    me = c.post(f"/auth/clinic-invites/{r.json()['id']}/decline", headers=a).json()
    assert me["clinic_invites"] == [] and [m["clinic_id"] for m in me["memberships"]] == [str(clinic_a.id)]
    assert all(m["id"] != r.json()["id"] for m in c.get("/clinic/staff", headers=b, params={"include_inactive": True}).json())
    assert me["physio_verification"] is None  # B's registration number never reached A's account


def test_changing_a_staff_email_needs_it_verified_again(env):
    from app.models.user import User

    c, db, clinics, tag, _ = env
    owner_a, clinic_a = clinics["a"]
    a = _login(c, owner_a.email, "owner-pass-1", clinic_a.id)
    r = _add_staff(c, a, f"pnx-inv-old-{tag}@test.physionexs.com")
    person = db.get(User, uuid.UUID(r.json()["user_id"]))
    person.email_verified = True
    db.flush()
    new = f"pnx-inv-new-{tag}@test.physionexs.com"
    assert c.put(f"/clinic/staff/{r.json()['id']}", headers=a, json={"email": new}).status_code == 200
    db.refresh(person)
    assert person.email == new and person.email_verified is False


def test_google_two_factor_step_is_rate_limited(env):
    import pyotp

    from app.core.security import create_purpose_token, new_totp_secret

    c, db, clinics, _, _ = env
    owner_a, _ = clinics["a"]
    owner_a.totp_secret = new_totp_secret()
    owner_a.totp_enabled = True
    db.flush()
    token = create_purpose_token("totp_pending", {"uid": str(owner_a.id)}, minutes=5)
    ip = {"X-Forwarded-For": f"198.51.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}
    right = pyotp.TOTP(owner_a.totp_secret).now()
    wrong = f"{(int(right) + 500_000) % 1_000_000:06d}"
    for _ in range(5):
        assert c.post("/auth/google/totp", headers=ip, json={"pending_token": token, "code": wrong}).status_code == 401
    r = c.post("/auth/google/totp", headers=ip, json={"pending_token": token, "code": right})
    assert r.status_code == 429 and "15 minutes" in r.json()["detail"]
