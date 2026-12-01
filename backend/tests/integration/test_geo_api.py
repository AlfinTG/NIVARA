"""Integration tests for Geo API (GET /api/v1/geo/repeat-intensity)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.complaints import Complaint
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_reference(db: Session) -> tuple[Department, Category]:
    dept = db.query(Department).filter(Department.name == "Water Supply").first()
    if dept is None:
        dept = Department(id=uuid.uuid4(), name="Water Supply")
        db.add(dept)
        db.flush()
    cat = Category(department_id=dept.id, name="Leak")
    db.add(cat)
    rc = RootCause(code="INFRA_FAULT", label="Infra / test", description="desc")
    db.add(rc)
    db.flush()
    return dept, cat


def _make_complaint(
    db: Session,
    dept_id: uuid.UUID,
    cat_id: uuid.UUID,
    district: str,
    block: str | None,
    ward: str | None,
    is_repeat: bool,
    suffix: str,
) -> None:
    db.add(
        Complaint(
            id=uuid.uuid4(),
            ref_hash=f"hash-{suffix}",
            department_id=dept_id,
            category_id=cat_id,
            text_redacted="redacted",
            language="en",
            district=district,
            block=block,
            ward=ward,
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
            status="open",
            is_repeat=is_repeat,
        )
    )


# ---------------------------------------------------------------------------
# Auth tests
# ---------------------------------------------------------------------------


def test_geo_unauthenticated(client: TestClient) -> None:
    resp = client.get("/api/v1/geo/repeat-intensity")
    assert resp.status_code == 401


def test_geo_officer_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "officer@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_geo_supervisor_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "supervisor@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_geo_admin_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Response structure
# ---------------------------------------------------------------------------


def test_geo_response_structure(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    dept, cat = _seed_reference(temp_db)
    _make_complaint(temp_db, dept.id, cat.id, "Bhopal", "Block-A", "W-01", False, "s1")
    _make_complaint(temp_db, dept.id, cat.id, "Bhopal", "Block-A", "W-01", True, "s2")
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    data = resp.json()
    assert data["synthetic"] is True
    assert "cells" in data
    assert "total_cells" in data
    assert data["total_cells"] == len(data["cells"])


def test_geo_no_text_fields(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Response body must not contain complaint text or action_text."""
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    body = resp.text.lower()
    assert "text_redacted" not in body
    assert "action_text" not in body
    assert "complaint_text" not in body


# ---------------------------------------------------------------------------
# Data correctness
# ---------------------------------------------------------------------------


def test_geo_repeat_rate_computed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """2 repeat out of 4 complaints in one ward → 0.5."""
    dept, cat = _seed_reference(temp_db)
    for i, is_rep in enumerate([True, True, False, False]):
        _make_complaint(temp_db, dept.id, cat.id, "Bhopal", "Block-A", "W-01", is_rep, f"r{i}")
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    cells = resp.json()["cells"]
    ward_cell = next(
        c for c in cells if c["district"] == "Bhopal" and c["ward"] == "W-01"
    )
    assert ward_cell["complaint_count"] == 4
    assert ward_cell["repeat_count"] == 2
    assert abs(ward_cell["repeat_rate"] - 0.5) < 0.001


def test_geo_small_count_areas_included(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Areas with count=1 must still be included — no unfair filtering."""
    dept, cat = _seed_reference(temp_db)
    _make_complaint(temp_db, dept.id, cat.id, "Indore", "Block-X", "W-99", False, "tiny")
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    cells = resp.json()["cells"]
    indore_cells = [c for c in cells if c["district"] == "Indore"]
    assert len(indore_cells) == 1
    assert indore_cells[0]["complaint_count"] == 1


# ---------------------------------------------------------------------------
# District scoping
# ---------------------------------------------------------------------------


def test_geo_officer_scoped_to_district(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Bhopal officer sees only Bhopal cells, not Indore."""
    dept, cat = _seed_reference(temp_db)
    _make_complaint(temp_db, dept.id, cat.id, "Bhopal", "Block-A", "W-01", False, "bh1")
    _make_complaint(temp_db, dept.id, cat.id, "Indore", "Block-B", "W-02", False, "in1")
    temp_db.commit()

    token = _login(client, "officer@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    cells = resp.json()["cells"]
    districts = {c["district"] for c in cells}
    assert "Bhopal" in districts
    assert "Indore" not in districts


def test_geo_supervisor_sees_all_districts(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    dept, cat = _seed_reference(temp_db)
    _make_complaint(temp_db, dept.id, cat.id, "Bhopal", "Block-A", "W-01", False, "bh2")
    _make_complaint(temp_db, dept.id, cat.id, "Indore", "Block-B", "W-02", False, "in2")
    temp_db.commit()

    token = _login(client, "supervisor@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    cells = resp.json()["cells"]
    districts = {c["district"] for c in cells}
    assert "Bhopal" in districts
    assert "Indore" in districts


def test_geo_supervisor_scoped_to_department(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Supervisor sees only their department's aggregates across districts."""
    water, water_cat = _seed_reference(temp_db)
    other = Department(id=uuid.uuid4(), name="Other Department")
    temp_db.add(other)
    temp_db.flush()
    other_cat = Category(department_id=other.id, name="Other")
    temp_db.add(other_cat)
    temp_db.flush()

    _make_complaint(
        temp_db, water.id, water_cat.id, "Bhopal", "Block-A", "W-01", False, "sup-water"
    )
    _make_complaint(
        temp_db, other.id, other_cat.id, "Bhopal", "Block-A", "W-99", False, "sup-other"
    )
    temp_db.commit()

    token = _login(client, "supervisor@test.gov.in")
    resp = client.get(
        "/api/v1/geo/repeat-intensity",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    cells = resp.json()["cells"]
    assert any(c["ward"] == "W-01" for c in cells)
    assert not any(c["ward"] == "W-99" for c in cells)
