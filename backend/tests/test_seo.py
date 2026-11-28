"""Crawler pages for the public directory (app/routers/seo.py).

The head/body rewrite runs without a database; the endpoint flow is opt-in (PNX_INTEGRATION=1) and rolled back.
"""

import os
import uuid
from datetime import time

import pytest

from app.routers import seo

integration = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")

SHELL = """<!doctype html><html><head>
<meta name="description" content="Default" />
<link rel="canonical" href="https://www.physionexs.com/" />
<meta property="og:url" content="https://www.physionexs.com/" />
<meta property="og:title" content="Default" />
<meta property="og:description" content="Default" />
<meta name="twitter:title" content="Default" />
<meta name="twitter:description" content="Default" />
<title>Physionexs · Recover with a plan</title>
</head><body><div id="root"></div><script type="module" src="/assets/index-abc.js"></script></body></html>"""


def test_render_page_swaps_head_and_fills_root():
    page = seo.render_page(SHELL, path="/physios/1", title='Dr. A "B" & Co', description="Knee <pain>", body="<h1>Dr. A</h1>",
                           json_ld={"name": "</script><b>"}, noindex=True)
    assert "<title>Dr. A &quot;B&quot; &amp; Co</title>" in page
    assert '<link rel="canonical" href="https://www.physionexs.com/physios/1" />' in page
    assert '<meta property="og:url" content="https://www.physionexs.com/physios/1" />' in page
    assert '<meta name="description" content="Knee &lt;pain&gt;" />' in page
    assert '<meta name="twitter:description" content="Knee &lt;pain&gt;" />' in page
    assert "Default" not in page
    assert "<\\/script>" in page and "</script><b>" not in page  # JSON-LD can't close its own tag
    assert '<meta name="robots" content="noindex" />' in page
    assert '<div id="root"><div class="mx-auto max-w-3xl px-4 py-10"><h1>Dr. A</h1></div></div>' in page
    assert '/assets/index-abc.js' in page  # the SPA still boots


def test_clip_and_rupees():
    assert seo._clip("a " * 200, 20).endswith("…") and len(seo._clip("a " * 200, 20)) <= 20
    assert seo._clip("  short  text ") == "short text"
    assert seo._rupees(50000) == "₹500" and seo._rupees(None) is None


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy.orm import Session

    from app.db.session import engine, get_db
    from app.main import app
    from app.models import Clinic, User
    from app.models.clinic import Branch, PhysioProfile, VerificationStatus
    from app.models.scheduling import Availability
    from app.models.user import UserRole

    monkeypatch.setattr(seo, "_fetch_shell", lambda: SHELL)
    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    tag = uuid.uuid4().hex[:8]
    physio = User(full_name="PNX TEST Seo Physio", email=f"pnx-seo-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    pending = User(full_name="PNX TEST Seo Pending", email=f"pnx-seo-p-{tag}@test.physionexs.com", role=UserRole.PHYSIO)
    db.add_all([physio, pending])
    db.flush()
    clinic = Clinic(name=f"PNX TEST Seo Clinic {tag}", slug=f"pnx-seo-{tag}", owner_user_id=physio.id, phone="+912000000000")
    db.add(clinic)
    db.flush()
    branch = Branch(clinic_id=clinic.id, name="Main", area="Baner", city="Pune")
    db.add(branch)
    db.flush()
    db.add(PhysioProfile(user_id=physio.id, registration_no=f"REG-SEO-{tag}", qualification="MPT (Ortho)", specializations=["Orthopaedic"],
                         experience_years=8, verification_status=VerificationStatus.APPROVED, offers_in_clinic=True, fee_in_clinic_paise=60000))
    db.add(PhysioProfile(user_id=pending.id, registration_no=f"REG-SEO-P-{tag}", verification_status=VerificationStatus.PENDING))
    for u in (physio, pending):
        db.add(Availability(physio_user_id=u.id, branch_id=branch.id, weekday=0, start_time=time(9), end_time=time(13), slot_minutes=30))
    db.flush()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app), str(physio.id), str(pending.id), str(clinic.id), clinic.name
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


@integration
def test_directory_pages_and_sitemap(env):
    c, physio_id, pending_id, clinic_id, clinic_name = env

    r = c.get(f"/seo/physios/{physio_id}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "<title>PNX TEST Seo Physio, physiotherapist in Pune · Physionexs</title>" in r.text
    assert f'href="https://www.physionexs.com/physios/{physio_id}"' in r.text
    assert "MPT (Ortho)" in r.text and "8 years&#x27; experience" in r.text and "₹600" in r.text
    assert '"@type": "Person"' in r.text and f'href="/clinics/{clinic_id}"' in r.text
    assert "noindex" not in r.text

    # Unverified, unknown and malformed ids: the SPA shell with 404 and noindex.
    for bad in (pending_id, str(uuid.uuid4()), "not-a-uuid"):
        r = c.get(f"/seo/physios/{bad}")
        assert r.status_code == 404 and "noindex" in r.text and 'id="root"' in r.text

    r = c.get(f"/seo/clinics/{clinic_id}")
    assert r.status_code == 200 and f"<title>{clinic_name}, Pune: physiotherapists · Physionexs</title>" in r.text
    assert f'href="/physios/{physio_id}"' in r.text and "PNX TEST Seo Pending" not in r.text
    assert '"@type": "Physiotherapy"' in r.text and "+912000000000" in r.text
    assert c.get(f"/seo/clinics/{uuid.uuid4()}").status_code == 404

    r = c.get("/seo/find")
    assert r.status_code == 200 and f'href="/physios/{physio_id}"' in r.text and "PNX TEST Seo Pending" not in r.text

    r = c.get("/seo/sitemap.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    assert f"https://www.physionexs.com/physios/{physio_id}</loc>" in r.text
    assert f"https://www.physionexs.com/clinics/{clinic_id}</loc>" in r.text
    assert pending_id not in r.text and "https://www.physionexs.com/find</loc>" in r.text
