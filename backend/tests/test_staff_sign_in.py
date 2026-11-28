"""Clinic team sign-in: a temporary password only lets you choose a new one, and new staff can be emailed a link to set
their own password (so the owner never knows it).

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import re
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
    from app.services import email

    mails: list[tuple] = []
    monkeypatch.setattr(email, "send_email", lambda to, subject, text, html=None, reply_to=None: mails.append((to, subject, text)))
    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    owner = User(full_name="PNX TEST Owner", email=f"pnx-ssi-owner-{tag}@test.physionexs.com", password_hash=hash_password("owner-pass-1"), role=UserRole.PHYSIO)
    db.add(owner)
    db.flush()
    clinic = Clinic(name="PNX TEST Link Clinic", slug=f"pnx-ssi-{tag}", owner_user_id=owner.id)
    db.add(clinic)
    db.flush()
    db.add(ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER))
    db.add(Branch(clinic_id=clinic.id, name="PNX TEST Branch", city="Pune"))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    try:
        c = TestClient(app)
        ip = {"X-Forwarded-For": f"198.51.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"}
        yield c, ip, _login(c, ip, owner.email, "owner-pass-1", clinic.id), clinic, tag, mails
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


def _login(c, ip, email, password, clinic_id=None):
    r = c.post("/auth/login", headers=ip, json={"identifier": email, "password": password, "intent": "clinic"})
    assert r.status_code == 200, r.text
    h = {**ip, "Authorization": f"Bearer {r.json()['access_token']}"}
    return {**h, "X-Clinic-Id": str(clinic_id)} if clinic_id else h


def test_temporary_password_only_lets_you_choose_a_new_one(env):
    c, ip, owner, clinic, tag, _ = env
    email = f"pnx-ssi-temp-{tag}@test.physionexs.com"
    assert c.post("/clinic/staff", headers=owner, json={"full_name": "PNX TEST Temp", "email": email, "password": "temp-pass-1"}).status_code == 201
    s = _login(c, ip, email, "temp-pass-1", clinic.id)
    r = c.get("/clinic/attendance/me", headers=s)
    assert r.status_code == 403 and "new password" in r.json()["detail"]
    assert c.get("/auth/me", headers=s).json()["must_change_password"] is True
    t = c.post("/auth/password/change", headers=s, json={"current_password": "temp-pass-1", "new_password": "own-pass-1"})
    assert t.status_code == 200
    s = {**s, "Authorization": f"Bearer {t.json()['access_token']}"}
    assert c.get("/clinic/attendance/me", headers=s).status_code == 200


def test_new_staff_set_their_own_password_from_an_emailed_link(env):
    c, ip, owner, clinic, tag, mails = env
    email = f"pnx-ssi-link-{tag}@test.physionexs.com"
    r = c.post("/clinic/staff", headers=owner, json={"full_name": "PNX TEST Linked", "email": email})
    assert r.status_code == 201 and r.json()["link_sent"] is True and r.json()["has_password"] is False and r.json()["can_send_link"] is True
    member_id = r.json()["id"]
    to, subject, text = mails[-1]
    assert to == email and "PNX TEST Link Clinic" in subject and "7 days" in text
    token = re.search(r"token=([^&\s]+)", text).group(1)
    assert c.post("/auth/password/reset-link", json={"token": token, "new_password": "chosen-pass-1"}).status_code == 204
    assert c.post("/auth/password/reset-link", json={"token": token, "new_password": "again-pass-1"}).status_code == 400  # works once
    s = _login(c, ip, email, "chosen-pass-1", clinic.id)
    assert c.get("/clinic/attendance/me", headers=s).status_code == 200  # no forced change: they chose it themselves

    # The owner can send another (e.g. they forgot it); it lasts a day, and only a few go out per day.
    r = c.post(f"/clinic/staff/{member_id}/send-link", headers=owner)
    assert r.status_code == 200 and "24 hours" in mails[-1][2]
    for _ in range(3):
        assert c.post(f"/clinic/staff/{member_id}/send-link", headers=owner).status_code == 200
    assert c.post(f"/clinic/staff/{member_id}/send-link", headers=owner).status_code == 429


def test_no_sign_in_link_for_accounts_the_clinic_does_not_manage(env):
    c, _, owner, clinic, tag, _ = env
    me = c.get("/auth/me", headers=owner).json()
    own_row = next(m for m in c.get("/clinic/staff", headers=owner).json() if m["user_id"] == me["id"])
    assert own_row["can_send_link"] is False
    assert c.post(f"/clinic/staff/{own_row['id']}/send-link", headers=owner).status_code == 409
