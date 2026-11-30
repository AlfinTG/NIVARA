"""Audit log helper for recording system and user actions safely."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.models.orm.ops import AuditLog


def build_audit_entry(
    *,
    action: str,
    entity: str,
    entity_id: str,
    actor_id: uuid.UUID | None = None,
    input_hash: str | None = None,
    output_snapshot: dict[str, Any] | None = None,
    timestamp: datetime | None = None,
) -> AuditLog:
    """Construct an append-only AuditLog ORM instance."""
    return AuditLog(
        timestamp=timestamp or datetime.now(UTC),
        actor_id=actor_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        input_hash=input_hash,
        output_snapshot=output_snapshot,
    )
