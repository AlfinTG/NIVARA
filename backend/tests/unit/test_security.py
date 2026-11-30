import uuid
from datetime import timedelta

import pytest

from app.core.dependencies import (
    get_officer_scope_filter,
    get_supervisor_scope_filter,
    get_user_scope_filter,
)
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.enums import UserRole
from app.models.orm.users import User


def test_password_hashing_and_verification() -> None:
    password = "CorrectSecretPassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password("", hashed) is False


def test_jwt_create_and_decode_valid() -> None:
    data = {"sub": str(uuid.uuid4()), "role": "officer"}
    token = create_access_token(data=data, expires_delta=timedelta(minutes=15))
    decoded = decode_access_token(token)

    assert decoded["sub"] == data["sub"]
    assert decoded["role"] == data["role"]
    assert "exp" in decoded
    assert "iat" in decoded


def test_jwt_expiry() -> None:
    data = {"sub": str(uuid.uuid4())}
    # Expire in the past
    token = create_access_token(data=data, expires_delta=timedelta(seconds=-10))

    with pytest.raises(Exception):
        decode_access_token(token)


def test_scope_helpers_officer() -> None:
    officer = User(
        id=uuid.uuid4(),
        email="off@test.gov.in",
        password_hash="xyz",
        role=UserRole.OFFICER.value,
        district_scope="Bhopal",
        department_scope=None,
    )
    assert get_officer_scope_filter(officer) == {"district": "Bhopal"}
    assert get_user_scope_filter(officer) == {"district": "Bhopal"}

    # Officer missing district scope raises 403
    officer_no_scope = User(
        id=uuid.uuid4(),
        email="off2@test.gov.in",
        password_hash="xyz",
        role=UserRole.OFFICER.value,
        district_scope=None,
        department_scope=None,
    )
    with pytest.raises(AppError) as exc_info:
        get_officer_scope_filter(officer_no_scope)
    assert exc_info.value.status_code == 403


def test_scope_helpers_supervisor() -> None:
    dept_id = uuid.uuid4()
    supervisor = User(
        id=uuid.uuid4(),
        email="sup@test.gov.in",
        password_hash="xyz",
        role=UserRole.SUPERVISOR.value,
        district_scope=None,
        department_scope=dept_id,
    )
    assert get_supervisor_scope_filter(supervisor) == {"department_id": dept_id}
    assert get_user_scope_filter(supervisor) == {"department_id": dept_id}

    # Supervisor missing department scope raises 403
    supervisor_no_scope = User(
        id=uuid.uuid4(),
        email="sup2@test.gov.in",
        password_hash="xyz",
        role=UserRole.SUPERVISOR.value,
        district_scope=None,
        department_scope=None,
    )
    with pytest.raises(AppError) as exc_info:
        get_supervisor_scope_filter(supervisor_no_scope)
    assert exc_info.value.status_code == 403


def test_scope_helpers_admin() -> None:
    admin = User(
        id=uuid.uuid4(),
        email="admin@test.gov.in",
        password_hash="xyz",
        role=UserRole.ADMIN.value,
        district_scope=None,
        department_scope=None,
    )
    # Admin is unrestricted (returns empty filter)
    assert get_officer_scope_filter(admin) == {}
    assert get_supervisor_scope_filter(admin) == {}
    assert get_user_scope_filter(admin) == {}
