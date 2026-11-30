"""Audit log helper and read-only query service with snapshot allow-list scrubbing."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.orm.ops import AuditLog
from app.models.schemas.audit import AuditLogItem, AuditLogListResponse

_ALLOWED_SNAPSHOT_KEYS: frozenset[str] = frozenset(
    {
        "accepted",
        "rejected",
        "duplicates",
        "counts_by_language",
        "pii_counts",
        "complaints_processed",
        "clusters_written",
        "alerts_written",
        "embedding_method",
        "llm_clusters",
        "rules_clusters",
        "block_count",
        "largest_block_size",
        "cache_hits",
        "cache_misses",
        "error_code",
        "root_cause_code",
        "confidence",
        "summary",
        "evidence_ids",
        "source",
        "fallback_used",
        "reason_code",
        "rule_hint_code",
        "model_name",
        "prompt_version",
        "cluster_id",
        "decision",
        "edited_code",
        "intervention_id",
        "status",
        "from_status",
        "to_status",
        "baseline_repeat_rate",
        "baseline_window_count",
        "post_repeat_rate",
        "post_window_count",
        "alert_id",
        "alert_type",
        "severity",
        "acknowledged",
    }
)


def scrub_output_snapshot(snapshot: dict[str, Any] | None) -> dict[str, Any] | None:
    """Return only allow-listed keys so complaint text or action_text never leak."""
    if snapshot is None:
        return None
    return {k: v for k, v in snapshot.items() if k in _ALLOWED_SNAPSHOT_KEYS}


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
        output_snapshot=scrub_output_snapshot(output_snapshot),
    )


def list_audit_logs(
    db: Session,
    *,
    entity: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    actor_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
) -> AuditLogListResponse:
    """Query append-only audit logs with filters and scrubbed snapshots."""
    query = db.query(AuditLog)
    if entity is not None:
        query = query.filter(AuditLog.entity == entity)
    if entity_id is not None:
        query = query.filter(AuditLog.entity_id == entity_id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    if date_from is not None:
        query = query.filter(AuditLog.timestamp >= date_from)
    if date_to is not None:
        query = query.filter(AuditLog.timestamp <= date_to)

    total = query.count()
    rows = (
        query.order_by(AuditLog.timestamp.desc(), AuditLog.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = [
        AuditLogItem(
            id=row.id,
            timestamp=row.timestamp,
            actor_id=row.actor_id,
            action=row.action,
            entity=row.entity,
            entity_id=row.entity_id,
            input_hash=row.input_hash,
            output_snapshot=scrub_output_snapshot(row.output_snapshot),
        )
        for row in rows
    ]
    return AuditLogListResponse(items=items, total=total, limit=limit, offset=offset)
