import uuid
from collections.abc import Callable
from typing import Any

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.models.db import get_db
from app.models.enums import UserRole
from app.models.orm.users import User


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(
            code="UNAUTHORIZED",
            message="Missing or invalid authentication token",
            status_code=401,
        )
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_access_token(token)
    except Exception:
        raise AppError(
            code="UNAUTHORIZED",
            message="Invalid or expired token",
            status_code=401,
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise AppError(
            code="UNAUTHORIZED",
            message="Invalid token payload",
            status_code=401,
        )

    try:
        user_id = uuid.UUID(str(user_id_str))
    except ValueError:
        raise AppError(
            code="UNAUTHORIZED",
            message="Invalid user identifier in token",
            status_code=401,
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise AppError(
            code="UNAUTHORIZED",
            message="User not found",
            status_code=401,
        )
    if not user.is_active:
        raise AppError(
            code="UNAUTHORIZED",
            message="User account is deactivated",
            status_code=401,
        )

    return user


def require_role(*roles: str | UserRole) -> Callable[[User], User]:
    role_values = {r.value if isinstance(r, UserRole) else r for r in roles}

    def role_checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in role_values:
            raise AppError(
                code="FORBIDDEN",
                message="You do not have permission to access this resource",
                status_code=403,
            )
        return user

    return role_checker


def get_officer_scope_filter(user: User) -> dict[str, Any]:
    """Returns filter dict for officer scoped by district, or raises 403."""
    if user.role == UserRole.ADMIN.value:
        return {}
    if user.role != UserRole.OFFICER.value or not user.district_scope:
        raise AppError(
            code="FORBIDDEN",
            message="User is not authorized with a valid district scope",
            status_code=403,
        )
    return {"district": user.district_scope}


def get_supervisor_scope_filter(user: User) -> dict[str, Any]:
    """Returns filter dict for supervisor scoped by department, or raises 403."""
    if user.role == UserRole.ADMIN.value:
        return {}
    if user.role != UserRole.SUPERVISOR.value or not user.department_scope:
        raise AppError(
            code="FORBIDDEN",
            message="User is not authorized with a valid department scope",
            status_code=403,
        )
    return {"department_id": user.department_scope}


def get_user_scope_filter(user: User) -> dict[str, Any]:
    """Returns scope filter dictionary for the user or raises 403."""
    if user.role == UserRole.ADMIN.value:
        return {}
    if user.role == UserRole.OFFICER.value:
        return get_officer_scope_filter(user)
    if user.role == UserRole.SUPERVISOR.value:
        return get_supervisor_scope_filter(user)
    raise AppError(
        code="FORBIDDEN",
        message="Role does not have valid resource access scope",
        status_code=403,
    )
