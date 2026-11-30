"""Interventions API router: create, list, and status transitions."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import InterventionStatus, UserRole
from app.models.orm.users import User
from app.models.schemas.interventions import (
    InterventionCreateRequest,
    InterventionListResponse,
    InterventionResponse,
    InterventionStatusUpdateRequest,
)
from app.services.interventions import (
    create_intervention,
    list_interventions,
    transition_intervention_status,
)

router = APIRouter(prefix="/interventions", tags=["interventions"])


@router.post("", response_model=InterventionResponse)
def post_intervention(
    payload: InterventionCreateRequest,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> InterventionResponse:
    return create_intervention(db, user=current_user, payload=payload)


@router.get("", response_model=InterventionListResponse)
def get_interventions(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    status: InterventionStatus | None = Query(default=None),
    cluster_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> InterventionListResponse:
    return list_interventions(
        db,
        user=current_user,
        limit=limit,
        offset=offset,
        status=status.value if status else None,
        cluster_id=cluster_id,
    )


@router.patch("/{intervention_id}/status", response_model=InterventionResponse)
def patch_intervention_status(
    intervention_id: uuid.UUID,
    payload: InterventionStatusUpdateRequest,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> InterventionResponse:
    return transition_intervention_status(
        db,
        intervention_id=intervention_id,
        user=current_user,
        new_status=payload.status,
    )
