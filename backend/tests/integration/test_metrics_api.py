"""Integration tests for Metrics API (GET /api/v1/metrics)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User
from app.models.orm.workflow import Alert, Intervention, Review


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_reference(db: Session) -> tuple[Department, Category]:
    """Return (department, category); creates them if absent."""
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


# ---------------------------------------------------------------------------
# Auth / access control
# ---------------------------------------------------------------------------


def test_metrics_unauthenticated(client: TestClient) -> None:
    resp = client.get("/api/v1/metrics")
    assert resp.status_code == 401


def test_metrics_officer_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "officer@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


def test_metrics_supervisor_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "supervisor@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


def test_metrics_admin_200(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# Response structure
# ---------------------------------------------------------------------------


def test_metrics_has_five_items(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["metrics"]) == 5


def test_metrics_all_synthetic(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    assert data["synthetic"] is True
    for item in data["metrics"]:
        assert item["synthetic"] is True, f"not synthetic: {item['name']}"


def test_metrics_no_complaint_text(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Response body must not contain complaint text or action_text."""
    _seed_reference(temp_db)

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    body = resp.text.lower()
    assert "action_text" not in body
    assert "complaint_text" not in body
    assert "text_redacted" not in body


# ---------------------------------------------------------------------------
# Review acceptance rate
# ---------------------------------------------------------------------------


def test_review_acceptance_zero_denominator(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """With no reviews in the DB, value == 'not enough data'."""
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "acceptance" in m["name"].lower())
    assert item["value"] == "not enough data"
    assert item["denominator"] == 0


def test_review_acceptance_computed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """3 accepted + 1 edited + 1 rejected → 4/5 = 0.8."""
    dept, cat = _seed_reference(temp_db)
    officer = seed_test_users["officer"]

    cluster = Cluster(
        id=uuid.uuid4(),
        department_id=dept.id,
        category_id=cat.id,
        district="Bhopal",
        location_level="district",
        location_share=1.0,
        size=3,
        first_seen=datetime(2026, 1, 1, tzinfo=UTC),
        last_seen=datetime(2026, 1, 10, tzinfo=UTC),
        status="new",
    )
    temp_db.add(cluster)
    temp_db.flush()

    decisions = ["accepted", "accepted", "accepted", "edited", "rejected"]
    for dec in decisions:
        temp_db.add(
            Review(
                id=uuid.uuid4(),
                cluster_id=cluster.id,
                officer_id=officer.id,
                decision=dec,
                created_at=datetime(2026, 1, 5, tzinfo=UTC),
            )
        )
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "acceptance" in m["name"].lower())
    assert item["value"] == pytest.approx(0.8, abs=0.001)
    assert item["numerator"] == 4
    assert item["denominator"] == 5


# ---------------------------------------------------------------------------
# Repeat rate
# ---------------------------------------------------------------------------


def test_repeat_rate_zero_denominator(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "repeat" in m["name"].lower())
    assert item["value"] == "not enough data"


def test_repeat_rate_computed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """2 repeat out of 5 total → 0.4."""
    dept, cat = _seed_reference(temp_db)

    for i in range(5):
        temp_db.add(
            Complaint(
                id=uuid.uuid4(),
                ref_hash=f"hash{i}",
                department_id=dept.id,
                category_id=cat.id,
                text_redacted="redacted",
                language="en",
                district="Bhopal",
                created_at=datetime(2026, 1, i + 1, tzinfo=UTC),
                status="open",
                is_repeat=(i < 2),
            )
        )
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "repeat" in m["name"].lower())
    assert item["value"] == pytest.approx(0.4, abs=0.001)
    assert item["numerator"] == 2
    assert item["denominator"] == 5


# ---------------------------------------------------------------------------
# Action closure rate
# ---------------------------------------------------------------------------


def test_action_closure_zero_denominator(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "closure" in m["name"].lower())
    assert item["value"] == "not enough data"


def test_action_closure_computed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """1 done out of 3 interventions → 0.3333."""
    dept, cat = _seed_reference(temp_db)
    admin = seed_test_users["admin"]

    cluster = Cluster(
        id=uuid.uuid4(),
        department_id=dept.id,
        category_id=cat.id,
        district="Bhopal",
        location_level="district",
        location_share=1.0,
        size=3,
        first_seen=datetime(2026, 1, 1, tzinfo=UTC),
        last_seen=datetime(2026, 1, 10, tzinfo=UTC),
        status="new",
    )
    temp_db.add(cluster)
    temp_db.flush()

    statuses = ["done", "in_progress", "proposed"]
    for s in statuses:
        temp_db.add(
            Intervention(
                id=uuid.uuid4(),
                cluster_id=cluster.id,
                action_text="some action",
                owner_role="officer",
                status=s,
                created_by=admin.id,
                created_at=datetime(2026, 1, 5, tzinfo=UTC),
            )
        )
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "closure" in m["name"].lower())
    assert item["value"] == pytest.approx(1 / 3, abs=0.001)
    assert item["numerator"] == 1
    assert item["denominator"] == 3


# ---------------------------------------------------------------------------
# Time to identify
# ---------------------------------------------------------------------------


def test_time_to_identify_no_alerts(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "time" in m["name"].lower())
    assert item["value"] == "not enough data"


def test_time_to_identify_computed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Cluster first_seen 2026-01-01, alert at 2026-01-04 → 3.0 days."""
    dept, cat = _seed_reference(temp_db)

    cluster = Cluster(
        id=uuid.uuid4(),
        department_id=dept.id,
        category_id=cat.id,
        district="Bhopal",
        location_level="district",
        location_share=1.0,
        size=3,
        first_seen=datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        last_seen=datetime(2026, 1, 10, tzinfo=UTC),
        status="new",
    )
    temp_db.add(cluster)
    temp_db.flush()

    alert = Alert(
        id=uuid.uuid4(),
        cluster_id=cluster.id,
        type="spike",
        severity="high",
        created_at=datetime(2026, 1, 4, 0, 0, tzinfo=UTC),
    )
    temp_db.add(alert)
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    data = resp.json()
    item = next(m for m in data["metrics"] if "time" in m["name"].lower())
    assert item["value"] == pytest.approx(3.0, abs=0.01)
    assert item["numerator"] == 1


# ---------------------------------------------------------------------------
# Classification agreement
# ---------------------------------------------------------------------------


def test_classification_agreement_from_file(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
    tmp_path: Path,
) -> None:
    """When a valid eval file exists, value is read from it."""
    fake_eval = {
        "method": "tfidf",
        "overall_agreement": 0.85,
        "evaluated_clusters": 100,
        "caveat": "Synthetic only.",
    }
    fake_file = tmp_path / "rootcause_eval_tfidf.json"
    fake_file.write_text(json.dumps(fake_eval))

    with patch("app.services.metrics._EVAL_FILE", fake_file):
        token = _login(client, "admin@test.gov.in")
        resp = client.get(
            "/api/v1/metrics", headers={"Authorization": f"Bearer {token}"}
        )
    data = resp.json()
    item = next(m for m in data["metrics"] if "classification" in m["name"].lower())
    assert item["value"] == pytest.approx(0.85, abs=0.001)
    assert item["synthetic"] is True


def test_classification_agreement_missing_file(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
    tmp_path: Path,
) -> None:
    """When eval file is missing, value == 'not yet measured'."""
    missing = tmp_path / "no_such_file.json"

    with patch("app.services.metrics._EVAL_FILE", missing):
        token = _login(client, "admin@test.gov.in")
        resp = client.get(
            "/api/v1/metrics", headers={"Authorization": f"Bearer {token}"}
        )
    data = resp.json()
    item = next(m for m in data["metrics"] if "classification" in m["name"].lower())
    assert item["value"] == "not yet measured"


# ---------------------------------------------------------------------------
# Scope isolation
# ---------------------------------------------------------------------------


def test_repeat_rate_officer_district_scoped(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    dept, cat = _seed_reference(temp_db)
    for i, district, repeat in [
        (1, "Bhopal", True), (2, "Bhopal", False),
        (3, "Indore", True), (4, "Indore", True),
    ]:
        temp_db.add(Complaint(
            id=uuid.uuid4(), ref_hash=f"scope-hash-{i}", department_id=dept.id,
            category_id=cat.id, text_redacted="redacted", language="en",
            district=district, created_at=datetime(2026, 1, i, tzinfo=UTC),
            status="open", is_repeat=repeat,
        ))
    temp_db.commit()
    token = _login(client, "officer@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    item = next(m for m in resp.json()["metrics"] if "repeat" in m["name"].lower())
    assert item["numerator"] == 1
    assert item["denominator"] == 2
    assert item["value"] == pytest.approx(0.5)


def test_repeat_rate_supervisor_department_scoped(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    dept, cat = _seed_reference(temp_db)
    other = Department(id=uuid.uuid4(), name="Roads")
    temp_db.add(other)
    temp_db.flush()
    other_cat = Category(department_id=other.id, name="Pothole")
    temp_db.add(other_cat)
    temp_db.flush()
    for i, department, category, repeat in [
        (1, dept, cat, True), (2, dept, cat, False),
        (3, other, other_cat, True), (4, other, other_cat, True),
    ]:
        temp_db.add(Complaint(
            id=uuid.uuid4(), ref_hash=f"dept-hash-{i}", department_id=department.id,
            category_id=category.id, text_redacted="redacted", language="en",
            district="Bhopal", created_at=datetime(2026, 1, i, tzinfo=UTC),
            status="open", is_repeat=repeat,
        ))
    temp_db.commit()
    token = _login(client, "supervisor@test.gov.in")
    resp = client.get("/api/v1/metrics", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    item = next(m for m in resp.json()["metrics"] if "repeat" in m["name"].lower())
    assert item["numerator"] == 1
    assert item["denominator"] == 2
    assert item["value"] == pytest.approx(0.5)
