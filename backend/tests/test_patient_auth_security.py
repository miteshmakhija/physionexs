"""Patient sign-in safeguards: Google claiming an unverified account, and per-IP limits on sign-up and failed sign-ins.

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

    from app.db.session import engine, get_db
    from app.main import app
    from app.routers import auth
    from app.services import google

    mails: list[tuple] = []
    monkeypatch.setattr(auth.mailer, "send_email", lambda to, subject, text, html=None, reply_to=None: mails.append((to, subject, text)))
    who: dict = {}
    monkeypatch.setattr(auth.google, "identity_from_code", lambda code, redirect_uri: google.GoogleIdentity(**who))
    conn = engine.connect()
    outer = conn.begin()
    db = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield TestClient(app), db, who, mails
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        outer.rollback()
        conn.close()


def _ip() -> dict:
    """A fresh documentation-range IP per test, so limits from other runs never interfere."""
    n = uuid.uuid4().int
    return {"X-Forwarded-For": f"198.51.{n % 250}.{(n >> 8) % 250}"}


def test_google_claims_an_account_someone_else_registered(env):
    from sqlalchemy import select

    from app.models.user import RefreshToken, User

    c, db, who, mails = env
    ip = _ip()
    email = f"pnx-claim-{uuid.uuid4().hex[:8]}@test.physionexs.com"
    # Someone who doesn't own the inbox registers it with their own password and has a live session.
    r = c.post("/auth/register/patient", headers=ip, json={"full_name": "PNX TEST Squatter", "email": email, "password": "attacker-pass"})
    assert r.status_code == 201
    uid = uuid.UUID(r.json()["user"]["id"])
    assert db.get(User, uid).email_verified is False

    # The real owner arrives with Google: same account, but the squatter's password and sessions are gone.
    who.update(sub=f"pnx-sub-{uuid.uuid4().hex}", email=email, name="PNX TEST Owner", picture=None)
    r = c.post("/auth/google", headers=ip, json={"code": "x" * 20, "redirect_uri": "https://www.physionexs.com/auth/google/callback", "intent": "patient"})
    assert r.status_code == 200 and r.json()["user"]["id"] == str(uid)
    user = db.get(User, uid)
    db.refresh(user)
    assert user.email_verified and user.password_hash is None and user.google_sub == who["sub"]
    live = db.scalars(select(RefreshToken).where(RefreshToken.user_id == uid, RefreshToken.revoked_at.is_(None))).all()
    assert len(live) == 1  # only the session Google just opened
    assert c.post("/auth/login", headers=ip, json={"identifier": email, "password": "attacker-pass", "intent": "patient"}).status_code == 401
    assert mails and mails[-1][0] == email and "removed the password" in mails[-1][2]

    # Signing in with Google again changes nothing more and sends nothing.
    n = len(mails)
    assert c.post("/auth/google", headers=ip, json={"code": "x" * 20, "redirect_uri": "https://www.physionexs.com/auth/google/callback", "intent": "patient"}).status_code == 200
    assert len(mails) == n


def test_google_first_sign_in_is_verified(env):
    from app.models.user import User

    c, db, who, _ = env
    who.update(sub=f"pnx-sub-{uuid.uuid4().hex}", email=f"pnx-g-{uuid.uuid4().hex[:8]}@test.physionexs.com", name="PNX TEST Google", picture=None)
    r = c.post("/auth/google", headers=_ip(), json={"code": "x" * 20, "redirect_uri": "https://www.physionexs.com/auth/google/callback", "intent": "patient"})
    assert r.status_code == 200
    assert db.get(User, uuid.UUID(r.json()["user"]["id"])).email_verified is True


def test_signups_are_limited_per_ip(env):
    c, _, _, _ = env
    ip, tag = _ip(), uuid.uuid4().hex[:8]
    body = lambda i: {"full_name": "PNX TEST Bot", "email": f"pnx-bot-{tag}-{i}@test.physionexs.com", "password": "password123"}  # noqa: E731
    for i in range(10):
        assert c.post("/auth/register/patient", headers=ip, json=body(i)).status_code == 201
    r = c.post("/auth/register/patient", headers=ip, json=body(10))
    assert r.status_code == 429 and "network" in r.json()["detail"]
    assert c.post("/auth/register/patient", headers=_ip(), json=body(11)).status_code == 201  # another network is fine


def test_failed_sign_ins_are_limited_per_ip(env):
    c, _, _, _ = env
    ip, tag = _ip(), uuid.uuid4().hex[:8]
    # Guessing across many different (unknown) emails still counts against the IP.
    for i in range(30):
        r = c.post("/auth/login", headers=ip, json={"identifier": f"pnx-nobody-{tag}-{i}@test.physionexs.com", "password": "guess", "intent": "patient"})
        assert r.status_code == 401
    r = c.post("/auth/login", headers=ip, json={"identifier": f"pnx-nobody-{tag}@test.physionexs.com", "password": "guess", "intent": "patient"})
    assert r.status_code == 429 and "network" in r.json()["detail"]
    other = c.post("/auth/login", headers=_ip(), json={"identifier": f"pnx-nobody-{tag}@test.physionexs.com", "password": "guess", "intent": "patient"})
    assert other.status_code == 401
