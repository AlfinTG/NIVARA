"""Geo API router.

GET /api/v1/geo/repeat-intensity — all authenticated roles.
Officers see their district only; supervisors and admins see all.
Never returns complaint text or personal data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import UserRole
from app.models.orm.users import User
from app.models.schemas.geo import GeoRepeatIntensityResponse
from app.services.geo import get_repeat_intensity

router = APIRouter(prefix="/geo", tags=["geo"])


@router.get("/repeat-intensity", response_model=GeoRepeatIntensityResponse)
def get_geo_repeat_intensity(
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> GeoRepeatIntensityResponse:
    return get_repeat_intensity(db, current_user)
