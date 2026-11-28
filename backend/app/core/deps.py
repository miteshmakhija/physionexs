import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.clinic import ClinicMember, MembershipRole
from app.models.user import User, UserRole

DB = Annotated[Session, Depends(get_db)]

_bearer = HTTPBearer(auto_error=False)

# All a temporary password allows: load your account and choose a new password (refresh and logout don't need a user).
TEMPORARY_PASSWORD_ROUTES = {"/auth/me", "/auth/password/change"}
PASSWORD_CHANGE_REQUIRED = "Please choose a new password to continue. Your temporary password can only be used to set one."


def get_current_user(
    request: Request,
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found or disabled")
    if user.must_change_password and getattr(request.scope.get("route"), "path", None) not in TEMPORARY_PASSWORD_ROUTES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, PASSWORD_CHANGE_REQUIRED)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: UserRole) -> Callable[[User], User]:
    def dependency(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
        return user

    return dependency


def require_clinic_member(*roles: MembershipRole) -> Callable[..., ClinicMember]:
    """Resolves the clinic from the `X-Clinic-Id` header and checks the user works there with one of `roles`.

    Every clinic-scoped endpoint must use this so one clinic can never read another's data.
    """
    allowed = set(roles) or set(MembershipRole)

    def dependency(
        db: DB,
        user: CurrentUser,
        x_clinic_id: Annotated[uuid.UUID, Header(alias="X-Clinic-Id")],
    ) -> ClinicMember:
        member = db.scalar(
            select(ClinicMember).where(
                ClinicMember.clinic_id == x_clinic_id,
                ClinicMember.user_id == user.id,
                ClinicMember.is_active.is_(True),
            )
        )
        if member is None or member.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No access to this clinic")
        return member

    return dependency


def can_treat(member: ClinicMember) -> bool:
    """Physiotherapists and the owner work on patient records; so can staff the owner gives clinical access."""
    return member.role in (MembershipRole.OWNER, MembershipRole.PHYSIO) or member.clinical_access


def require_clinician() -> Callable[..., ClinicMember]:
    """A clinic member who may write patient records (see `can_treat`)."""
    base = require_clinic_member()

    def dependency(member: Annotated[ClinicMember, Depends(base)]) -> ClinicMember:
        if not can_treat(member):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Ask the clinic owner for clinical access to do this")
        return member

    return dependency


def require_admin(user: CurrentUser) -> User:
    """Super Admin, with two-factor authentication enabled (enforced outside development)."""
    from app.core.config import get_settings

    if user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
    if not user.totp_enabled and not get_settings().is_dev:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "totp_setup_required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]
