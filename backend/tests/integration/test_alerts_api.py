"""Integration tests for Alerts API (GET /alerts, POST /alerts/{id}/acknowledge)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import AlertSeverity, AlertType, UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User
from app.models.orm.workflow import Alert


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_alerts_fixture(
    db: Session,
    seed_test_users: dict[str, User],
) -> dict[str, uuid.UUID]:
    """
    Seed minimal reference data + two clusters with complaints + two alerts.

    C_BHOPAL: ward cluster, complaint in Bhopal, Water Supply dept
    C_INDORE: ward cluster, complaint in Indore, Water Supply dept

    ALERT_B: for C_BHOPAL (repeat_surge, medium)
    ALERT_I: for C_INDORE (spike, high)
    """
    # Root cause
    rc = RootCause(
        code="INFRA_FAULT",
        label="Infra Fault / हिंदी",
        description="desc",
    )
    db.add(rc)
    db.flush()

    water = db.query(Department).filter(Department.name == "Water Supply").one()
    cat = Category(department_id=water.id, name="Leaking Pipe")
    db.add(cat)
    db.flush()

    now = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)

    c_bhopal_id = uuid.uuid4()
    c_bhopal = Cluster(
        id=c_bhopal_id,
        department_id=water.id,
        category_id=cat.id,
        location_level="ward",
        district=None,
        block=None,
        ward="D1-B1-W01",
        location_share=1.0,
        size=10,
        repeat_rate=0.6,
        reopen_rate=0.1,
        fast_close_return_rate=0.1,
        root_cause_code="INFRA_FAULT",
        confidence=0.8,
        source="llm",
        summary="Leaking pipe cluster.",
        evidence_ids=[],
        first_seen=now,
        last_seen=now,
        status="new",
    )
    db.add(c_bhopal)

    c_indore_id = uuid.uuid4()
    c_indore = Cluster(
        id=c_indore_id,
        department_id=water.id,
        category_id=cat.id,
        location_level="ward",
        district=None,
        block=None,
        ward="D2-B1-W01",
        location_share=1.0,
        size=12,
        repeat_rate=0.7,
        reopen_rate=0.1,
        fast_close_return_rate=0.1,
        root_cause_code="INFRA_FAULT",
        confidence=0.9,
        source="llm",
        summary="Indore cluster.",
        evidence_ids=[],
        first_seen=now,
        last_seen=now,
        status="new",
    )
    db.add(c_indore)
    db.flush()

    # Complaints that link clusters to districts
    comp_bhopal = Complaint(
        id=uuid.uuid4(),
        cluster_id=c_bhopal_id,
        ref_hash="hash-b1-unique",
        department_id=water.id,
        category_id=cat.id,
        district="Bhopal",
        block="B1",
        ward="W01",
        status="open",
        language="en",
        created_at=now,
        closed_at=None,
        text_redacted="Water issue",
        is_repeat=False,
        reopen_count=0,
    )
    comp_indore = Complaint(
        id=uuid.uuid4(),
        cluster_id=c_indore_id,
        ref_hash="hash-i1-unique",
        department_id=water.id,
        category_id=cat.id,
        district="Indore",
        block="B2",
        ward="W02",
        status="open",
        language="en",
        created_at=now,
        closed_at=None,
        text_redacted="Water issue indore",
        is_repeat=False,
        reopen_count=0,
    )
    db.add_all([comp_bhopal, comp_indore])

    alert_b_id = uuid.uuid4()
    alert_b = Alert(
        id=alert_b_id,
        cluster_id=c_bhopal_id,
        type=AlertType.REPEAT_SURGE.value,
        severity=AlertSeverity.MEDIUM.value,
        created_at=now,
        acknowledged=False,
    )
    alert_i_id = uuid.uuid4()
    alert_i = Alert(
        id=alert_i_id,
        cluster_id=c_indore_id,
        type=AlertType.SPIKE.value,
        severity=AlertSeverity.HIGH.value,
        created_at=now,
        acknowledged=False,
    )
    db.add_all([alert_b, alert_i])
    db.commit()

    return {
        "c_bhopal": c_bhopal_id,
        "c_indore": c_indore_id,
        "alert_b": alert_b_id,
        "alert_i": alert_i_id,
    }


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def test_alerts_401_no_token(client: TestClient, seed_test_users: dict) -> None:
    resp = client.get("/api/v1/alerts")
    assert resp.status_code == 401


def test_alerts_200_officer(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


def test_alerts_200_supervisor(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "supervisor@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


def test_alerts_200_admin(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


# ---------------------------------------------------------------------------
# District scoping
# ---------------------------------------------------------------------------


def test_alerts_officer_district_scoped(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Bhopal officer sees only the Bhopal alert, not the Indore one."""
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    returned_ids = {item["id"] for item in body["items"]}
    assert str(ids["alert_b"]) in returned_ids
    assert str(ids["alert_i"]) not in returned_ids


def test_alerts_supervisor_department_scoped(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Supervisor sees alerts for their department, excluding foreign departments."""
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    foreign_dept = Department(id=uuid.uuid4(), name="Roads")
    temp_db.add(foreign_dept)
    temp_db.flush()
    foreign_cat = Category(department_id=foreign_dept.id, name="Potholes")
    temp_db.add(foreign_cat)
    temp_db.flush()
    now = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    foreign_cluster = Cluster(
        id=uuid.uuid4(), department_id=foreign_dept.id, category_id=foreign_cat.id,
        location_level="district", district="Bhopal", block=None, ward=None,
        location_share=1.0, size=3, repeat_rate=0.5, reopen_rate=0.0,
        fast_close_return_rate=0.0, root_cause_code="INFRA_FAULT", confidence=0.5,
        source="rules", summary="Foreign department cluster", evidence_ids=[],
        first_seen=now, last_seen=now, status="new",
    )
    temp_db.add(foreign_cluster)
    temp_db.flush()
    foreign_alert = Alert(
        id=uuid.uuid4(), cluster_id=foreign_cluster.id, type="spike",
        severity="high", created_at=now, acknowledged=False,
    )
    temp_db.add(foreign_alert)
    temp_db.commit()

    token = _login(client, "supervisor@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    returned_ids = {item["id"] for item in resp.json()["items"]}
    assert str(ids["alert_b"]) in returned_ids
    assert str(ids["alert_i"]) in returned_ids
    assert str(foreign_alert.id) not in returned_ids


def test_alerts_indore_officer_district_scoped(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """An Indore officer sees only the Indore alert."""
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    # Seed a second officer in Indore
    indore_officer = User(
        email="indore2@test.gov.in",
        password_hash=hash_password("ValidPassword123!"),
        role=UserRole.OFFICER.value,
        district_scope="Indore",
        department_scope=None,
        is_active=True,
    )
    temp_db.add(indore_officer)
    temp_db.commit()

    token = _login(client, "indore2@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    returned_ids = {item["id"] for item in body["items"]}
    assert str(ids["alert_i"]) in returned_ids
    assert str(ids["alert_b"]) not in returned_ids


# ---------------------------------------------------------------------------
# No complaint text in response
# ---------------------------------------------------------------------------


def test_alerts_response_has_no_text_fields(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert "text" not in item
        assert "action_text" not in item
        assert "text_redacted" not in item


# ---------------------------------------------------------------------------
# Acknowledge
# ---------------------------------------------------------------------------


def test_acknowledge_officer_own_district(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{ids['alert_b']}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["acknowledged"] is True
    assert body["already_acknowledged"] is False


def test_acknowledge_officer_other_district_forbidden(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Bhopal officer cannot acknowledge an Indore alert."""
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{ids['alert_i']}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_acknowledge_supervisor(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "supervisor@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{ids['alert_i']}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["acknowledged"] is True


def test_acknowledge_supervisor_other_department_forbidden(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Supervisor cannot acknowledge an alert belonging to another department."""
    _seed_alerts_fixture(temp_db, seed_test_users)
    foreign_dept = Department(id=uuid.uuid4(), name="Roads")
    temp_db.add(foreign_dept)
    temp_db.flush()
    foreign_cat = Category(department_id=foreign_dept.id, name="Potholes")
    temp_db.add(foreign_cat)
    temp_db.flush()
    now = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    foreign_cluster = Cluster(
        id=uuid.uuid4(), department_id=foreign_dept.id, category_id=foreign_cat.id,
        location_level="district", district="Bhopal", block=None, ward=None,
        location_share=1.0, size=3, repeat_rate=0.5, reopen_rate=0.0,
        fast_close_return_rate=0.0, root_cause_code="INFRA_FAULT", confidence=0.5,
        source="rules", summary="Foreign cluster", evidence_ids=[],
        first_seen=now, last_seen=now, status="new",
    )
    temp_db.add(foreign_cluster)
    temp_db.flush()
    foreign_alert = Alert(
        id=uuid.uuid4(), cluster_id=foreign_cluster.id, type="spike",
        severity="high", created_at=now, acknowledged=False,
    )
    temp_db.add(foreign_alert)
    temp_db.commit()

    token = _login(client, "supervisor@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{foreign_alert.id}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_acknowledge_admin_forbidden(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "admin@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{ids['alert_b']}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_acknowledge_idempotent(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    headers = {"Authorization": f"Bearer {token}"}

    r1 = client.post(f"/api/v1/alerts/{ids['alert_b']}/acknowledge", headers=headers)
    assert r1.status_code == 200
    assert r1.json()["already_acknowledged"] is False

    r2 = client.post(f"/api/v1/alerts/{ids['alert_b']}/acknowledge", headers=headers)
    assert r2.status_code == 200
    assert r2.json()["already_acknowledged"] is True


def test_acknowledge_writes_audit_row(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    ids = _seed_alerts_fixture(temp_db, seed_test_users)
    token = _login(client, "officer@test.gov.in")
    client.post(
        f"/api/v1/alerts/{ids['alert_b']}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    audit = (
        temp_db.query(AuditLog)
        .filter(
            AuditLog.action == "alert.acknowledge",
            AuditLog.entity == "alert",
            AuditLog.entity_id == str(ids["alert_b"]),
        )
        .first()
    )
    assert audit is not None
    assert audit.output_snapshot is not None
    assert "action_text" not in audit.output_snapshot


def test_acknowledge_not_found(
    client: TestClient,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "officer@test.gov.in")
    resp = client.post(
        f"/api/v1/alerts/{uuid.uuid4()}/acknowledge",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404
