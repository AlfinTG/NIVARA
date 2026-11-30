"""Metrics API router.

GET /api/v1/metrics — all authenticated roles (officer, supervisor, admin).
Returns the five system measures.  Never returns complaint text or action_text.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import UserRole
from app.models.orm.users import User
from app.models.schemas.metrics import MetricsResponse
from app.services.metrics import compute_metrics

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.get("", response_model=MetricsResponse)
def get_metrics(
    current_user: User = Depends(  # noqa: ARG001
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> MetricsResponse:
    return compute_metrics(db)
