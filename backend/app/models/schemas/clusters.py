"""Pydantic schemas for cluster read routes and officer/supervisor reviews."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ReviewDecision, RootCauseCode


class ClusterItem(BaseModel):
    """Summary row for a cluster in list/overview views (no complaint text)."""

    id: uuid.UUID
    department: str
    category: str
    location_level: str
    district: str | None = None
    block: str | None = None
    ward: str | None = None
    size: int
    repeat_rate: float
    reopen_rate: float
    fast_close_return_rate: float
    impact: float
    root_cause_code: str
    root_cause_label: str
    confidence: float
    low_confidence: bool
    source: str
    status: str
    first_seen: datetime
    last_seen: datetime
    latest_review_decision: str | None = None


class ClusterListResponse(BaseModel):
    """Paginated cluster list."""

    items: list[ClusterItem]
    total: int
    limit: int
    offset: int


class ReviewItem(BaseModel):
    """Review entry exposed in UI (reviewer role only, never email or user id)."""

    decision: str
    edited_code: str | None = None
    note: str | None = None
    created_at: datetime
    reviewer_role: str


class TimelinePoint(BaseModel):
    """Complaint/closure event for cluster timeline (no text, no ids)."""

    created_at: datetime
    closed_at: datetime | None = None
    status: str
    is_repeat: bool


class ClusterDetailResponse(ClusterItem):
    """Full cluster detail including hypothesis summary, reviews, and timeline."""

    summary: str
    root_cause_description: str
    evidence_total: int
    evidence_visible: int
    reviews: list[ReviewItem]
    timeline: list[TimelinePoint]
    timeline_truncated: bool


class EvidenceItem(BaseModel):
    """Cited redacted complaint belonging to a cluster."""

    id: uuid.UUID
    text_redacted: str
    language: str
    created_at: datetime
    closed_at: datetime | None = None
    status: str
    ward: str | None = None


class EvidenceListResponse(BaseModel):
    """Paginated evidence list for a cluster."""

    items: list[EvidenceItem]
    total: int
    visible: int
    limit: int
    offset: int


class ReviewCreateRequest(BaseModel):
    """Request body for submitting a cluster review."""

    decision: ReviewDecision
    edited_code: RootCauseCode | None = None
    note: str | None = Field(default=None, max_length=500)
