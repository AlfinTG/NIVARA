"""Integration tests for the read-only Audit Log API (admin only)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.ops import AuditLog
from app.models.orm.users import User


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_audit_rows(db: Session, n: int = 5) -> list[AuditLog]:
    """Insert n simple audit rows and return them."""
    rows: list[AuditLog] = []
    base = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    for i in range(n):
        row = AuditLog(
            id=uuid.uuid4(),
            timestamp=base + timedelta(hours=i),
            actor_id=uuid.uuid4(),
            action="test_action",
            entity="test_entity",
            entity_id=f"eid-{i}",
            input_hash=None,
            output_snapshot={"status": "ok", "count": i},
        )
        db.add(row)
        rows.append(row)
    db.commit()
    return rows


# ---------------------------------------------------------------------------
# Auth / access-control
# ---------------------------------------------------------------------------


def test_audit_401_no_token(client: TestClient, seed_test_users: dict[str, User]) -> None:
    resp = client.get("/api/v1/audit")
    assert resp.status_code == 401


def test_audit_403_officer(
    client: TestClient,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "officer@test.gov.in")
    resp = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_audit_403_supervisor(
    client: TestClient,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "supervisor@test.gov.in")
    resp = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403


def test_audit_200_admin(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 3)
    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 3


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------


def test_audit_filter_entity(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 3)
    # Add a row with a different entity
    extra = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 1, 10, tzinfo=UTC),
        actor_id=None,
        action="other_action",
        entity="other_entity",
        entity_id="x",
        output_snapshot=None,
    )
    temp_db.add(extra)
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"entity": "test_entity"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert all(item["entity"] == "test_entity" for item in body["items"])


def test_audit_filter_entity_id(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 4)
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"entity_id": "eid-2"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["entity_id"] == "eid-2"


def test_audit_filter_action(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 2)
    extra = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 1, 20, tzinfo=UTC),
        actor_id=None,
        action="special_action",
        entity="test_entity",
        entity_id="x",
        output_snapshot=None,
    )
    temp_db.add(extra)
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"action": "special_action"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["action"] == "special_action"


def test_audit_filter_actor_id(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    actor = uuid.uuid4()
    row = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 1, 5, tzinfo=UTC),
        actor_id=actor,
        action="scoped_action",
        entity="cluster",
        entity_id="c1",
        output_snapshot=None,
    )
    # Another row with different actor
    other = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 1, 6, tzinfo=UTC),
        actor_id=uuid.uuid4(),
        action="scoped_action",
        entity="cluster",
        entity_id="c2",
        output_snapshot=None,
    )
    temp_db.add_all([row, other])
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"actor_id": str(actor)},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["entity_id"] == "c1"


def test_audit_filter_date_range(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 5)  # 2026-01-01 12:00 to 2026-01-01 16:00
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={
            "date_from": "2026-01-01T13:00:00Z",
            "date_to": "2026-01-01T14:30:00Z",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    # hour 1 = 13:00, hour 2 = 14:00 — both within [13:00, 14:30]
    assert body["total"] == 2


# ---------------------------------------------------------------------------
# Pagination cap
# ---------------------------------------------------------------------------


def test_audit_pagination_cap_rejected(
    client: TestClient,
    seed_test_users: dict[str, User],
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 101},
    )
    assert resp.status_code in (400, 422)  # FastAPI/app validation error for le=100


def test_audit_pagination_offset(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    _seed_audit_rows(temp_db, 5)
    token = _login(client, "admin@test.gov.in")
    resp = client.get(
        "/api/v1/audit",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 2, "offset": 3},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 5
    assert len(body["items"]) == 2


# ---------------------------------------------------------------------------
# No write routes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method,path", [
    ("PUT", "/api/v1/audit"),
    ("PATCH", "/api/v1/audit"),
    ("DELETE", "/api/v1/audit"),
])
def test_audit_no_write_routes(
    client: TestClient,
    seed_test_users: dict[str, User],
    method: str,
    path: str,
) -> None:
    token = _login(client, "admin@test.gov.in")
    resp = client.request(method, path, headers={"Authorization": f"Bearer {token}"})
    # FastAPI returns 405 Method Not Allowed when path matches but method doesn't,
    # and 404 when neither matches. Either means no write handler is registered.
    assert resp.status_code in (404, 405)


# ---------------------------------------------------------------------------
# Scrubbing: action_text must never appear in output_snapshot
# ---------------------------------------------------------------------------


def test_audit_scrubs_action_text(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """
    Seed a row whose output_snapshot contains 'action_text' (not in allow-list)
    plus an allowed key ('status'). Verify action_text is absent from the response.
    """
    row = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 3, 1, tzinfo=UTC),
        actor_id=None,
        action="intervention.create",
        entity="intervention",
        entity_id="i1",
        output_snapshot={
            "action_text": "Inspect the site and repair immediately",
            "status": "proposed",
        },
    )
    temp_db.add(row)
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 1
    snapshot = items[0]["output_snapshot"]
    assert snapshot is not None
    assert "action_text" not in snapshot
    assert snapshot.get("status") == "proposed"


def test_audit_scrubs_complaint_text(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
) -> None:
    """Complaint text stored in output_snapshot must not leak through the API."""
    row = AuditLog(
        id=uuid.uuid4(),
        timestamp=datetime(2026, 3, 2, tzinfo=UTC),
        actor_id=None,
        action="ingest",
        entity="complaint",
        entity_id="comp-1",
        output_snapshot={
            "text": "My tap has no water since three days",
            "source": "mobile",
            "accepted": 1,
        },
    )
    temp_db.add(row)
    temp_db.commit()

    token = _login(client, "admin@test.gov.in")
    resp = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    items = resp.json()["items"]
    snapshot = items[0]["output_snapshot"]
    assert "text" not in snapshot
    assert snapshot.get("source") == "mobile"
    assert snapshot.get("accepted") == 1
