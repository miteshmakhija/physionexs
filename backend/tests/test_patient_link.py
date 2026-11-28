"""Patient records reach an app account only through a clinic invite, never by an unverified phone; login lockout.

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import uuid
from urllib.parse import parse_qs, urlparse

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


@pytest.fixture
def env():
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.core.security import create_access_token
    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Clinic, ClinicMember, User
    from app.models.clinic import MembershipRole
    from app.models.user import UserRole

    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    owner = User(full_name="PNX TEST Owner", email=f"pnx-link-o-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    db.add(owner)
    db.flush()
    clinic = Clinic(name=f"PNX TEST Link {tag}", slug=f"pnx-link-{tag}", owner_user_id=owner.id)
    db.add(clinic)
    db.flush()
    db.add(ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    c = TestClient(app)
    try:
        yield {"c": c, "db": db, "tag": tag, "clinic_name": clinic.name,
               "owner": {"Authorization": f"Bearer {create_access_token(owner.id, owner.role.value)}", "X-Clinic-Id": str(clinic.id)}}
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


def _phone(tag: str, n: int) -> str:
    return "+9189" + str(int(tag, 16) + n)[-8:].rjust(8, "0")


def _register(c, tag, n, phone=None, password="patient-password-1"):
    r = c.post("/auth/register/patient", json={"full_name": f"PNX TEST Pat{n}", "email": f"pnx-link-p{n}-{tag}@test.physionexs.com",
                                               "phone": phone, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_phone_alone_never_links_records(env):
    c, h, tag = env["c"], env["owner"], env["tag"]
    phone = _phone(tag, 1)
    walk = c.post("/clinic/patients", headers=h, json={"full_name": "Kavya Rao", "phone": phone, "age": 34, "sex": "F"}).json()
    # Someone signs up with Kavya's number: they must not see her file.
    _register(c, tag, 1, phone=phone)
    assert c.get(f"/clinic/patients/{walk['id']}", headers=h).json()["has_app"] is False

    # The other way round: a stranger registered first with a number, then the real person visits the clinic.
    phone2 = _phone(tag, 2)
    _register(c, tag, 2, phone=phone2)
    fresh = c.post("/clinic/patients", headers=h, json={"full_name": "Real Person", "phone": phone2, "age": 50, "sex": "M"}).json()
    assert c.get(f"/clinic/patients/{fresh['id']}", headers=h).json()["has_app"] is False


def test_clinic_invite_links_once(env):
    c, h, tag, db = env["c"], env["owner"], env["tag"], env["db"]
    from app.models.patient import Patient

    phone = _phone(tag, 3)
    walk = c.post("/clinic/patients", headers=h, json={"full_name": "Kavya Rao", "phone": phone, "age": 34, "sex": "F"}).json()
    inv = c.post(f"/clinic/patients/{walk['id']}/invite", headers=h).json()
    token = parse_qs(urlparse(inv["url"]).query)["t"][0]
    assert inv["whatsapp_url"].startswith("https://wa.me/91") and "Kavya" in inv["whatsapp_url"]

    info = c.get("/auth/patient-invite", params={"t": token}).json()
    assert info == {"clinic_name": env["clinic_name"], "first_name": "Kavya"}
    assert c.get("/auth/patient-invite", params={"t": token[:-4] + "abcd"}).status_code == 404

    me = _register(c, tag, 3)  # no phone given at all: the invite is what links
    r = c.post("/auth/patient-invite/accept", headers=me, json={"token": token})
    assert r.status_code == 200, r.text
    file = c.get(f"/clinic/patients/{walk['id']}", headers=h).json()
    assert file["has_app"] is True
    mine = db.scalar(select_patient_for(me, c))
    assert db.get(Patient, mine).phone == phone  # walk-in details carried over

    # Used: the link stops working, and the clinic can't invite an app user again.
    assert c.get("/auth/patient-invite", params={"t": token}).status_code == 410
    assert c.post("/auth/patient-invite/accept", headers=me, json={"token": token}).status_code == 410
    assert c.post(f"/clinic/patients/{walk['id']}/invite", headers=h).status_code == 409
    # A clinic account can't accept a patient invite.
    walk2 = c.post("/clinic/patients", headers=h, json={"full_name": "Second", "phone": _phone(tag, 4)}).json()
    t2 = parse_qs(urlparse(c.post(f"/clinic/patients/{walk2['id']}/invite", headers=h).json()["url"]).query)["t"][0]
    assert c.post("/auth/patient-invite/accept", headers={"Authorization": h["Authorization"]}, json={"token": t2}).status_code == 403


def select_patient_for(headers, c):
    from sqlalchemy import select

    from app.models.patient import Patient

    uid = c.get("/auth/me", headers=headers).json()["id"]
    return select(Patient.id).where(Patient.user_id == uid)


def test_wrong_passwords_lock_the_account_for_a_while(env):
    c, tag = env["c"], env["tag"]
    _register(c, tag, 5, password="right-password-1")
    email = f"pnx-link-p5-{tag}@test.physionexs.com"
    for _ in range(5):
        assert c.post("/auth/login", json={"identifier": email, "password": "wrong-password"}).status_code == 401
    r = c.post("/auth/login", json={"identifier": email, "password": "right-password-1"})
    assert r.status_code == 429 and "15 minutes" in r.json()["detail"]
    # Unknown emails get the same plain answer (nothing to lock, nothing revealed).
    assert c.post("/auth/login", json={"identifier": f"nobody-{tag}@test.physionexs.com", "password": "x"}).status_code == 401
