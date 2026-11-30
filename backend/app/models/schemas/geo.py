"""Pydantic schemas for the geo / repeat-intensity endpoint."""

from __future__ import annotations

from pydantic import BaseModel


class GeoCell(BaseModel):
    """Repeat intensity data for one geographic area."""

    district: str
    block: str | None
    ward: str | None
    complaint_count: int
    repeat_count: int
    repeat_rate: float | None  # None when complaint_count == 0


class GeoRepeatIntensityResponse(BaseModel):
    """Response envelope for GET /api/v1/geo/repeat-intensity."""

    cells: list[GeoCell]
    total_cells: int
    synthetic: bool = True
