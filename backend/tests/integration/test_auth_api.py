from datetime import timedelta

import pytest
from fastapi import APIRouter, Depends
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import require_role
from app.core.security import create_access_token
from app.models.enums import UserRole
from app.models.orm.users import User


def test_login_success(client: TestClient, seed_test_users: dict[str, User]) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "officer@test.gov.in", "password": "ValidPassword123!"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_login_unknown_email_generic_error(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@test.gov.in", "password": "ValidPassword123!"},
    )
    assert response.status_code == 401
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "Invalid email or password",
        "details": {},
    }


def test_login_wrong_password_generic_error(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "officer@test.gov.in", "password": "WrongPassword!"},
    )
    assert response.status_code == 401
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "Invalid email or password",
        "details": {},
    }


def test_login_inactive_user_rejected_with_generic_error(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@test.gov.in", "password": "ValidPassword123!"},
    )
    assert response.status_code == 401
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "Invalid email or password",
        "details": {},
    }


def test_login_rate_limiting(client: TestClient, seed_test_users: dict[str, User]) -> None:
    # 5 allowed attempts
    for _ in range(5):
        client.post(
            "/api/v1/auth/login",
            json={"email": "officer@test.gov.in", "password": "WrongPassword!"},
        )

    # 6th attempt must trigger 429
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "officer@test.gov.in", "password": "WrongPassword!"},
    )
    assert res.status_code == 429
    data = res.json()
    assert data["code"] == "TOO_MANY_REQUESTS"
    assert "Too many login attempts" in data["message"]
    assert data["details"] == {}


def test_auth_me_no_token_returns_401(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    data = response.json()
    assert data["code"] == "UNAUTHORIZED"
    assert "details" in data
    assert "traceback" not in response.text.lower()


def test_auth_me_invalid_token_returns_401(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_auth_me_expired_token_returns_401(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    officer = seed_test_users["officer"]
    token = create_access_token(
        data={"sub": str(officer.id), "role": officer.role},
        expires_delta=timedelta(seconds=-10),
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


def test_auth_me_success(client: TestClient, seed_test_users: dict[str, User]) -> None:
    officer = seed_test_users["officer"]
    token = create_access_token(
        data={"sub": str(officer.id), "role": officer.role}
    )
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "officer@test.gov.in"
    assert data["role"] == "officer"
    assert data["district_scope"] == "Bhopal"
    assert data["department_scope"] is None


def test_role_checks_with_throwaway_router(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    # Register throwaway router to test require_role without adding product routes
    test_router = APIRouter(prefix="/test-roles")

    @test_router.get("/admin-only")
    def admin_only_endpoint(user: User = Depends(require_role(UserRole.ADMIN))) -> dict[str, str]:
        return {"status": "admin_granted"}

    client.app.include_router(test_router)

    officer = seed_test_users["officer"]
    token_officer = create_access_token(data={"sub": str(officer.id), "role": officer.role})

    # Officer calling admin-only route gets 403
    res_officer = client.get(
        "/test-roles/admin-only",
        headers={"Authorization": f"Bearer {token_officer}"},
    )
    assert res_officer.status_code == 403
    assert res_officer.json()["code"] == "FORBIDDEN"

    admin = seed_test_users["admin"]
    token_admin = create_access_token(data={"sub": str(admin.id), "role": admin.role})

    # Admin calling admin-only route gets 200
    res_admin = client.get(
        "/test-roles/admin-only",
        headers={"Authorization": f"Bearer {token_admin}"},
    )
    assert res_admin.status_code == 200
    assert res_admin.json() == {"status": "admin_granted"}


def test_user_role_scope_check_constraint_rejects_invalid_officer(temp_db: Session) -> None:
    # Officer without district_scope violates ck_users_role_scope
    invalid_officer = User(
        email="invalid_officer@test.gov.in",
        password_hash="hashed",
        role=UserRole.OFFICER.value,
        district_scope=None,
        department_scope=None,
        is_active=True,
    )
    temp_db.add(invalid_officer)
    with pytest.raises(IntegrityError):
        temp_db.commit()
    temp_db.rollback()
