"""Pydantic schemas for read-only audit log queries."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditLogItem(BaseModel):
    """Single scrubbed audit log entry."""

    id: uuid.UUID
    timestamp: datetime
    actor_id: uuid.UUID | None = None
    action: str
    entity: str
    entity_id: str
    input_hash: str | None = None
    output_snapshot: dict[str, Any] | None = None


class AuditLogListResponse(BaseModel):
    """Paginated audit log response."""

    items: list[AuditLogItem]
    total: int
    limit: int
    offset: int
