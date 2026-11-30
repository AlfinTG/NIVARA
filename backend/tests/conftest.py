# ruff: noqa: E402
import os
import uuid
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Set required environment variables before importing settings
os.environ["JWT_SECRET"] = "test-secret-key-for-jwt-signing-minimum-32-chars"
os.environ["SALT_SECRET"] = "test-salt-secret-key-for-hashing-references"
os.environ["DEMO_USER_PASSWORD"] = "test-demo-password-123"

import app.models.orm  # noqa: F401
from app.core.config import get_settings
from app.core.dependencies import get_db
from app.core.rate_limit import login_limiter
from app.core.security import hash_password
from app.main import create_app
from app.models.db import Base
from app.models.enums import UserRole
from app.models.orm.reference import Department
from app.models.orm.users import User


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> None:
    login_limiter.reset()


@pytest.fixture
def temp_db(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(temp_db: Session) -> Generator[TestClient, None, None]:
    get_settings.cache_clear()
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        yield temp_db

    app.dependency_overrides[get_db] = override_get_db
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def seed_test_users(temp_db: Session) -> dict[str, User]:
    pw_hash = hash_password("ValidPassword123!")

    # Department for supervisor
    dept = Department(id=uuid.uuid4(), name="Water Supply")
    temp_db.add(dept)
    temp_db.flush()

    officer = User(
        email="officer@test.gov.in",
        password_hash=pw_hash,
        role=UserRole.OFFICER.value,
        district_scope="Bhopal",
        department_scope=None,
        is_active=True,
    )
    supervisor = User(
        email="supervisor@test.gov.in",
        password_hash=pw_hash,
        role=UserRole.SUPERVISOR.value,
        district_scope=None,
        department_scope=dept.id,
        is_active=True,
    )
    admin = User(
        email="admin@test.gov.in",
        password_hash=pw_hash,
        role=UserRole.ADMIN.value,
        district_scope=None,
        department_scope=None,
        is_active=True,
    )
    inactive = User(
        email="inactive@test.gov.in",
        password_hash=pw_hash,
        role=UserRole.OFFICER.value,
        district_scope="Bhopal",
        department_scope=None,
        is_active=False,
    )

    temp_db.add_all([officer, supervisor, admin, inactive])
    temp_db.commit()

    return {
        "officer": officer,
        "supervisor": supervisor,
        "admin": admin,
        "inactive": inactive,
    }
