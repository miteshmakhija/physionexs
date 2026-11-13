"""Speciality list, owner editing a team physio's profile and hours, and the public clinic page.

The speciality rules run without a database; the API flow is opt-in (PNX_INTEGRATION=1) and rolled back.
"""

import os
import uuid
from datetime import time

import pytest
from fastapi import HTTPException

from app.services.specialities import SPECIALITIES, check_specializations, specialities_for

integration = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


def test_specialities_from_list_or_already_held():
    assert check_specializations(["Neurological", "Sports", "Neurological"], []) == ["Neurological", "Sports"]
    # A free-text value already on the profile can stay until it's removed...
    assert check_specializations(["Kneee", "Sports"], ["Kneee"]) == ["Kneee", "Sports"]
    # ...but new free text is refused.
    with pytest.raises(HTTPException) as e:
        check_specializations(["Knee"], ["Kneee"])
    assert e.value.status_code == 422 and "Knee" in e.value.detail
    assert len(SPECIALITIES) <= 12  # PhysioProfileIn allows at most 12


def test_problem_words_map_to_specialities():
    assert specialities_for("Knee pain") == ["Orthopaedic", "Pain management"]
    assert specialities_for("lower back pain") == ["Spine & posture", "Pain management"]
    assert specialities_for("vertigo") == ["Vestibular"]
    assert specialities_for("after knee replacement surgery") == ["Orthopaedic", "Post-operative rehab"]
    assert specialities_for("Dr. Sharma") == []
    assert specialities_for("sports injury") == ["Sports"]


@pytest.fixture
def env():
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.core.security import create_access_token
    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Clinic, ClinicMember, User
    from app.models.clinic import Branch, MembershipRole, PhysioProfile, VerificationStatus
    from app.models.scheduling import Availability
    from app.models.user import UserRole

    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    owner = User(full_name="PNX TEST Owner", email=f"pnx-team-o-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    neuro = User(full_name="PNX TEST Neuro Physio", email=f"pnx-team-n-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    other = User(full_name="PNX TEST Other Owner", email=f"pnx-team-x-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    db.add_all([owner, neuro, other])
    db.flush()
    clinic = Clinic(name=f"PNX TEST Multi {tag}", slug=f"pnx-team-{tag}", owner_user_id=owner.id)
    elsewhere = Clinic(name=f"PNX TEST Elsewhere {tag}", slug=f"pnx-team-x-{tag}", owner_user_id=other.id)
    db.add_all([clinic, elsewhere])
    db.flush()
    branch = Branch(clinic_id=clinic.id, name="Main", city="Pune", hours="Mon–Sat · 9–7")
    db.add(branch)
    o_member = ClinicMember(clinic_id=clinic.id, user_id=owner.id, role=MembershipRole.OWNER)
    n_member = ClinicMember(clinic_id=clinic.id, user_id=neuro.id, role=MembershipRole.PHYSIO)
    x_member = ClinicMember(clinic_id=elsewhere.id, user_id=other.id, role=MembershipRole.OWNER)
    db.add_all([o_member, n_member, x_member])
    db.flush()
    for u, specs in ((owner, ["Orthopaedic", "Kneee"]), (neuro, [])):
        db.add(PhysioProfile(user_id=u.id, registration_no=f"REG-{tag}-{u.full_name[-6:]}", specializations=specs,
                             verification_status=VerificationStatus.APPROVED, offers_in_clinic=True, fee_in_clinic_paise=50000))
    db.add(Availability(physio_user_id=owner.id, branch_id=branch.id, weekday=0, start_time=time(9), end_time=time(13), slot_minutes=30))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    tok = lambda u, c: {"Authorization": f"Bearer {create_access_token(u.id, u.role.value)}", "X-Clinic-Id": str(c.id)}  # noqa: E731
    try:
        yield {"c": TestClient(app), "owner": tok(owner, clinic), "neuro": tok(neuro, clinic), "other": tok(other, elsewhere),
               "clinic": str(clinic.id), "branch": str(branch.id), "n_member": str(n_member.id), "neuro_id": str(neuro.id)}
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


PROFILE = {"qualification": "MPT (Neuro)", "specializations": ["Neurological", "Vestibular"], "languages": ["English"],
           "offers_in_clinic": True, "offers_online": False, "fee_in_clinic_paise": 60000}


@integration
def test_owner_fills_in_team_physio_and_clinic_page_groups_them(env):
    c, m = env["c"], env["n_member"]
    assert c.get("/physios/specialities").json()[:2] == ["Orthopaedic", "Neurological"]

    # Only the owner, and only for their own team.
    assert c.put(f"/clinic/staff/{m}/physio-profile", headers=env["neuro"], json=PROFILE).status_code == 403
    assert c.put(f"/clinic/staff/{m}/physio-profile", headers=env["other"], json=PROFILE).status_code == 404
    r = c.put(f"/clinic/staff/{m}/physio-profile", headers=env["owner"], json=PROFILE)
    assert r.status_code == 200, r.text
    assert r.json()["specializations"] == ["Neurological", "Vestibular"]
    assert c.get("/clinic/physio-profile", headers=env["neuro"]).json()["qualification"] == "MPT (Neuro)"
    bad = c.put(f"/clinic/staff/{m}/physio-profile", headers=env["owner"], json={**PROFILE, "specializations": ["Brain stuff"]})
    assert bad.status_code == 422

    # Not public until they have hours; the owner sets those too.
    page = c.get(f"/clinics/{env['clinic']}").json()
    assert [p["full_name"] for p in page["physios"]] == ["PNX TEST Owner"]
    hours = {"items": [{"branch_id": env["branch"], "weekday": 2, "start_time": "10:00", "end_time": "14:00", "slot_minutes": 30}]}
    r = c.put(f"/clinic/staff/{m}/availability", headers=env["owner"], json=hours)
    assert r.status_code == 200 and len(r.json()) == 1
    assert len(c.get("/clinic/availability", headers=env["neuro"]).json()) == 1

    page = c.get(f"/clinics/{env['clinic']}").json()
    by_name = {p["full_name"]: p for p in page["physios"]}
    assert set(by_name) == {"PNX TEST Owner", "PNX TEST Neuro Physio"}
    assert by_name["PNX TEST Neuro Physio"]["specializations"] == ["Neurological", "Vestibular"]
    assert all(p["clinic_id"] == env["clinic"] for p in page["physios"])
    assert page["branches"][0]["hours"] == "Mon–Sat · 9–7" and page["specialities"][0] == "Orthopaedic"

    # Searching in a patient's words finds the physio whose speciality treats it.
    found = c.get("/physios", params={"q": "vertigo"}).json()
    assert env["neuro_id"] in [p["id"] for p in found["items"]]
    found = c.get("/physios", params={"speciality": "Vestibular", "q": "PNX TEST"}).json()
    assert [p["id"] for p in found["items"]] == [env["neuro_id"]]
    assert c.get(f"/clinics/{uuid.uuid4()}").status_code == 404
