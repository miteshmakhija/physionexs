"""Price list and packages, staff given clinical access, and self check-in/out.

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

    from app.core.security import create_access_token
    from app.db.base import Base
    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Clinic, ClinicMember, User
    from app.models.clinic import MembershipRole
    from app.models.user import UserRole

    conn = engine.connect()
    outer = conn.begin()
    # Until the migration is applied on this database, create its tables/columns inside the transaction (rolled back below).
    for t in ("price_items", "patient_packages", "package_sessions"):
        Base.metadata.tables[t].create(conn, checkfirst=True)
    conn.exec_driver_sql("ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS sessions integer")
    conn.exec_driver_sql("ALTER TABLE clinic_members ADD COLUMN IF NOT EXISTS clinical_access boolean NOT NULL DEFAULT false")
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    owner = User(full_name="PNX TEST Owner", email=f"pnx-price-o-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    staff = User(full_name="PNX TEST Physio", email=f"pnx-price-s-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    other = User(full_name="PNX TEST Other", email=f"pnx-price-x-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    db.add_all([owner, staff, other])
    db.flush()
    clinic = Clinic(name=f"PNX TEST Prices {tag}", slug=f"pnx-price-{tag}", owner_user_id=owner.id)
    elsewhere = Clinic(name=f"PNX TEST Elsewhere {tag}", slug=f"pnx-price-x-{tag}", owner_user_id=other.id)
    db.add_all([clinic, elsewhere])
    db.flush()
    staff.role = UserRole.STAFF
    s_member = ClinicMember(clinic_id=clinic.id, user_id=staff.id, role=MembershipRole.STAFF)
    db.add_all([
        ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER),
        s_member,
        ClinicMember(clinic_id=elsewhere.id, user_id=other.id, role=MembershipRole.OWNER),
    ])
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    tok = lambda u, c: {"Authorization": f"Bearer {create_access_token(u.id, u.role.value)}", "X-Clinic-Id": str(c.id)}  # noqa: E731
    try:
        yield {"c": TestClient(app), "owner": tok(owner, clinic), "staff": tok(staff, clinic), "other": tok(other, elsewhere), "s_member": str(s_member.id), "tag": tag}
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


def test_owner_keeps_a_price_list(env):
    c, h = env["c"], env["owner"]
    assert c.get("/clinic/price-list", headers=h).json() == []
    r = c.post("/clinic/price-list", headers=h, json={"name": "Package · 10 sessions", "detail": "Valid 30 days", "rate_paise": 900_000})
    assert r.status_code == 201, r.text
    pkg = r.json()
    c.post("/clinic/price-list", headers=h, json={"name": "Physiotherapy session", "rate_paise": 90_000})
    assert [p["name"] for p in c.get("/clinic/price-list", headers=h).json()] == ["Package · 10 sessions", "Physiotherapy session"]

    r = c.put(f"/clinic/price-list/{pkg['id']}", headers=h, json={"name": "Package · 10 sessions", "detail": None, "rate_paise": 850_000})
    assert r.status_code == 200 and r.json()["rate_paise"] == 850_000 and r.json()["detail"] is None

    # Owner only, and only their own clinic's list.
    assert c.get("/clinic/price-list", headers=env["staff"]).status_code == 403
    assert c.post("/clinic/price-list", headers=env["staff"], json={"name": "X", "rate_paise": 1}).status_code == 403
    assert c.get("/clinic/price-list", headers=env["other"]).json() == []
    assert c.put(f"/clinic/price-list/{pkg['id']}", headers=env["other"], json={"name": "X", "rate_paise": 1}).status_code == 404
    assert c.delete(f"/clinic/price-list/{pkg['id']}", headers=env["other"]).status_code == 404
    assert c.post("/clinic/price-list", headers=h, json={"name": "", "rate_paise": 100}).status_code == 422

    assert c.delete(f"/clinic/price-list/{pkg['id']}", headers=h).status_code == 204
    assert [p["name"] for p in c.get("/clinic/price-list", headers=h).json()] == ["Physiotherapy session"]


def _patient(env):
    phone = "+9190" + str(int(env["tag"], 16))[-8:].rjust(8, "0")
    r = env["c"].post("/clinic/patients", headers=env["owner"], json={"full_name": "PNX TEST Patient", "phone": phone, "age": 40, "sex": "M"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_package_sessions_are_tracked_and_voided_with_the_invoice(env):
    c, h = env["c"], env["owner"]
    cp = _patient(env)
    body = {"clinic_patient_id": cp, "items": [
        {"description": "Package · 10 sessions", "rate_paise": 900_000, "sessions": 10},
        {"description": "Kinesio taping", "rate_paise": 30_000},
    ]}
    inv = c.post("/clinic/invoices", headers=h, json=body).json()
    assert [i["sessions"] for i in inv["items"]] == [10, None]
    pkgs = c.get(f"/clinic/packages/patient/{cp}", headers=h).json()
    assert len(pkgs) == 1 and pkgs[0]["sessions_total"] == 10 and pkgs[0]["sessions_used"] == 0 and pkgs[0]["invoice_number"] == inv["number"]
    pid = pkgs[0]["id"]

    # The front desk (plain staff) marks sessions used, and can undo one.
    r = c.post(f"/clinic/packages/{pid}/use", headers=env["staff"], json={})
    assert r.status_code == 200, r.text
    r = c.post(f"/clinic/packages/{pid}/use", headers=env["staff"], json={"note": "Knee, IFT"}).json()
    assert r["sessions_used"] == 2 and r["uses"][1]["note"] == "Knee, IFT" and r["uses"][0]["by"] == "PNX TEST Physio"
    r = c.delete(f"/clinic/packages/{pid}/uses/{r['uses'][0]['id']}", headers=env["staff"]).json()
    assert r["sessions_used"] == 1
    assert c.post(f"/clinic/packages/{pid}/use", headers=env["other"], json={}).status_code == 404

    # Two packages on one line: quantity multiplies the sessions; a full package refuses more.
    small = c.post("/clinic/invoices", headers=h, json={"clinic_patient_id": cp, "items": [{"description": "Package · 1 session", "rate_paise": 100, "sessions": 1, "quantity": 2}]}).json()
    spid = next(p["id"] for p in c.get(f"/clinic/packages/patient/{cp}", headers=h).json() if p["invoice_id"] == small["id"])
    for _ in range(2):
        assert c.post(f"/clinic/packages/{spid}/use", headers=h, json={}).status_code == 200
    assert c.post(f"/clinic/packages/{spid}/use", headers=h, json={}).status_code == 409

    assert c.post(f"/clinic/invoices/{inv['id']}/void", headers=h).status_code == 200
    assert c.post(f"/clinic/packages/{pid}/use", headers=h, json={}).status_code == 409
    assert next(p for p in c.get(f"/clinic/packages/patient/{cp}", headers=h).json() if p["id"] == pid)["is_void"]

    # Price list items carry the session count.
    r = c.post("/clinic/price-list", headers=h, json={"name": "Package · 20 sessions", "rate_paise": 1_800_000, "sessions": 20})
    assert r.json()["sessions"] == 20


def test_owner_gives_staff_clinical_access(env):
    c, s = env["c"], env["staff"]
    cp = _patient(env)
    me = c.get("/auth/me", headers=s).json()
    assert me["memberships"][0]["can_treat"] is False
    assert c.post(f"/clinic/patients/{cp}/consultations", headers=s, json={"subjective": "Back pain"}).status_code == 403

    r = c.put(f"/clinic/staff/{env['s_member']}", headers=env["owner"], json={"clinical_access": True})
    assert r.status_code == 200 and r.json()["clinical_access"] is True
    assert c.get("/auth/me", headers=s).json()["memberships"][0]["can_treat"] is True
    r = c.post(f"/clinic/patients/{cp}/consultations", headers=s, json={"subjective": "Back pain"})
    assert r.status_code == 201, r.text
    plan = c.post(f"/clinic/patients/{cp}/care-plans", headers=s, json={"condition": "Low back pain", "goal": "Pain free"})
    assert plan.status_code == 201, plan.text
    # ...but a prescription needs a registered physiotherapist.
    rx = c.post(f"/clinic/care-plans/{plan.json()['id']}/prescriptions", headers=s)
    assert rx.status_code == 403 and "registration" in rx.json()["detail"]

    # Only staff carry the switch; it can be taken away again.
    c.put(f"/clinic/staff/{env['s_member']}", headers=env["owner"], json={"clinical_access": False})
    assert c.post(f"/clinic/patients/{cp}/consultations", headers=s, json={"subjective": "x"}).status_code == 403
    assert c.put(f"/clinic/staff/{env['s_member']}", headers=s, json={"clinical_access": True}).status_code == 403


def test_self_check_in_and_out(env):
    c, s = env["c"], env["staff"]
    assert c.get("/clinic/attendance/me", headers=s).json()["check_in"] is None
    assert c.post("/clinic/attendance/check-out", headers=s).status_code == 409
    r = c.post("/clinic/attendance/check-in", headers=s).json()
    assert r["today"] == "present" and r["check_in"]
    assert c.post("/clinic/attendance/check-in", headers=s).status_code == 409
    out = c.post("/clinic/attendance/check-out", headers=s).json()
    assert out["check_out"] and c.get("/clinic/attendance/me", headers=s).json()["check_out"] == out["check_out"]
    assert c.post("/clinic/attendance/check-out", headers=s).status_code == 409
