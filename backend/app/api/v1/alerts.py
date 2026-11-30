"""Alerts API router (GET list, POST acknowledge). Read-only for admin."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import UserRole
from app.models.orm.users import User
from app.models.schemas.alerts import AcknowledgeResponse, AlertListResponse
from app.services.alert_queries import acknowledge_alert, list_alerts

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse)
def get_alerts(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> AlertListResponse:
    return list_alerts(db, current_user, limit=limit, offset=offset)


@router.post("/{alert_id}/acknowledge", response_model=AcknowledgeResponse)
def post_acknowledge_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> AcknowledgeResponse:
    return acknowledge_alert(db, alert_id, current_user)
