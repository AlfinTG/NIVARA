"""Pydantic schemas for suggested actions and interventions."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import InterventionStatus, RootCauseCode


class ActionTemplateResponse(BaseModel):
    """One static preventive action template."""

    template_id: str
    action_text: str
    owner_role: str
    suggested_due_days: int


class SuggestedActionsResponse(BaseModel):
    """Response for GET /api/v1/clusters/{id}/suggested-actions."""

    cluster_id: uuid.UUID
    effective_root_cause_code: RootCauseCode
    cause_origin: Literal["ai_hypothesis", "officer_edit", "rejected_fallback"]
    templates: list[ActionTemplateResponse]


class InterventionCreateRequest(BaseModel):
    """Request body for POST /api/v1/interventions."""

    cluster_id: uuid.UUID
    action_text: str = Field(..., min_length=1, max_length=1000)
    owner_role: str = Field(..., min_length=1, max_length=100)
    due_date: date | None = None
    template_id: str | None = Field(default=None, max_length=50)


class InterventionStatusUpdateRequest(BaseModel):
    """Request body for PATCH /api/v1/interventions/{id}/status."""

    status: InterventionStatus


MeasurementNote = Literal["measured", "baseline_only_pending_data", "not_applicable"]


class InterventionResponse(BaseModel):
    """Serialized intervention record (creator role only, no email or id)."""

    id: uuid.UUID
    cluster_id: uuid.UUID
    cluster_label: str
    action_text: str
    owner_role: str
    status: InterventionStatus
    due_date: date | None = None
    created_at: datetime
    closed_at: datetime | None = None
    baseline_repeat_rate: float | None = None
    baseline_window_count: int | None = None
    post_repeat_rate: float | None = None
    post_window_count: int | None = None
    measurement_note: MeasurementNote
    creator_role: str


class InterventionListResponse(BaseModel):
    """Paginated intervention list."""

    items: list[InterventionResponse]
    total: int
    limit: int
    offset: int
