"""Pydantic schemas for read-only alert queries and acknowledge response."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel


class AlertItem(BaseModel):
    """Single alert row (scrubbed — no complaint text or action_text)."""

    id: uuid.UUID
    cluster_id: uuid.UUID
    type: str
    severity: str
    created_at: datetime
    acknowledged: bool


class AlertListResponse(BaseModel):
    """Paginated alert list."""

    items: list[AlertItem]
    total: int
    limit: int
    offset: int


class AcknowledgeResponse(BaseModel):
    """Idempotent acknowledge result."""

    id: uuid.UUID
    acknowledged: bool
    already_acknowledged: bool
