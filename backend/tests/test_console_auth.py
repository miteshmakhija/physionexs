"""Practice console accounts: temporary passwords, changing a password, and registering without verification details.

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


@pytest.fixture
def env():
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.db.session import engine, get_db
    from app.main import app

    conn = engine.connect()
    outer = conn.begin()
    # Until the migration is applied on this database (rolled back below).
    conn.exec_driver_sql("ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password boolean NOT NULL DEFAULT false")
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield {"c": TestClient(app), "tag": uuid.uuid4().hex[:8]}
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


def _phone(tag: str, n: int) -> str:
    return "+9188" + str(int(tag, 16) + n)[-8:].rjust(8, "0")


def test_register_without_verification_then_add_it(env):
    c, tag = env["c"], env["tag"]
    r = c.post("/auth/register/physio", json={"full_name": "Dr. PNX Test", "email": f"pnx-ca-o-{tag}@test.physionexs.com", "phone": _phone(tag, 1),
                                              "password": "owner-password-1", "clinic_name": f"PNX TEST CA {tag}", "city": "Pune"})
    assert r.status_code == 201, r.text
    me = r.json()["user"]
    assert me["physio_verification"] is None and me["memberships"][0]["role"] == "owner"
    h = {"Authorization": f"Bearer {r.json()['access_token']}", "X-Clinic-Id": me["memberships"][0]["clinic_id"]}
    assert c.get("/clinic/physio-profile", headers=h).status_code == 404

    v = {"registration_no": "MH-PT-12345", "council": "Maharashtra state council", "qualification": "MPT (Ortho)"}
    r = c.post("/clinic/verification", headers=h, json=v)
    assert r.status_code == 201 and r.json()["verification_status"] == "pending"
    assert c.get("/auth/me", headers=h).json()["physio_verification"] == "pending"
    assert c.post("/clinic/verification", headers=h, json=v).status_code == 409
    env["owner"] = h


def test_staff_must_replace_temporary_password(env):
    c, tag = env["c"], env["tag"]
    test_register_without_verification_then_add_it(env)
    owner = env["owner"]
    email = f"pnx-ca-s-{tag}@test.physionexs.com"
    r = c.post("/clinic/staff", headers=owner, json={"full_name": "PNX TEST Desk", "email": email, "password": "temp-password-1", "role": "staff"})
    assert r.status_code == 201, r.text
    member_id = r.json()["id"]

    login = c.post("/auth/login", json={"identifier": email, "password": "temp-password-1", "intent": "clinic"}).json()
    assert login["user"]["must_change_password"] is True
    s = {"Authorization": f"Bearer {login['access_token']}"}
    assert c.post("/auth/password/change", headers=s, json={"current_password": "wrong", "new_password": "my-own-password-1"}).status_code == 400
    assert c.post("/auth/password/change", headers=s, json={"current_password": "temp-password-1", "new_password": "temp-password-1"}).status_code == 422
    r = c.post("/auth/password/change", headers=s, json={"current_password": "temp-password-1", "new_password": "my-own-password-1"})
    assert r.status_code == 200 and r.json()["user"]["must_change_password"] is False
    assert c.post("/auth/login", json={"identifier": email, "password": "my-own-password-1", "intent": "clinic"}).status_code == 200

    # The owner resetting it from Staff makes it temporary again.
    c.put(f"/clinic/staff/{member_id}", headers=owner, json={"password": "another-temp-1"})
    again = c.post("/auth/login", json={"identifier": email, "password": "another-temp-1", "intent": "clinic"}).json()
    assert again["user"]["must_change_password"] is True
