"""Geo service: aggregate complaint repeat intensity by ward/block.

Officers are scoped to their district_scope.
Supervisors and admins see all districts.

No complaint text, action_text, or personal data is returned.
Ward codes are fictional (synthetic dataset); no real coordinates exist.
"""

from __future__ import annotations

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.models.orm.complaints import Complaint
from app.models.orm.reference import Department
from app.models.orm.users import User
from app.models.schemas.geo import GeoCell, GeoRepeatIntensityResponse


def get_repeat_intensity(
    db: Session,
    current_user: User,
) -> GeoRepeatIntensityResponse:
    """Return complaint count and repeat rate per (district, block, ward)."""
    stmt = (
        select(
            Complaint.district,
            Complaint.block,
            Complaint.ward,
            func.count(Complaint.id).label("complaint_count"),
            func.sum(
                cast(Complaint.is_repeat, Integer)
            ).label("repeat_count"),
        )
        .group_by(Complaint.district, Complaint.block, Complaint.ward)
        .order_by(Complaint.district, Complaint.block, Complaint.ward)
    )

    # Officers are scoped to their district; supervisors to their department.
    if current_user.role == "officer" and current_user.district_scope:
        stmt = stmt.where(Complaint.district == current_user.district_scope)
    elif current_user.role == "supervisor" and current_user.department_scope:
        stmt = stmt.where(
            Complaint.department_id == current_user.department_scope
        )

    rows = db.execute(stmt).all()

    cells: list[GeoCell] = []
    for row in rows:
        total = int(row.complaint_count)
        repeats = int(row.repeat_count or 0)
        rate: float | None = round(repeats / total, 4) if total > 0 else None
        cells.append(
            GeoCell(
                district=row.district,
                block=row.block,
                ward=row.ward,
                complaint_count=total,
                repeat_count=repeats,
                repeat_rate=rate,
            )
        )

    return GeoRepeatIntensityResponse(
        cells=cells,
        total_cells=len(cells),
        synthetic=True,
    )
