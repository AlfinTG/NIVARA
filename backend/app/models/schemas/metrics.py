"""Pydantic schemas for the metrics endpoint."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class MetricItem(BaseModel):
    """A single system metric with its formula and computed value."""

    name: str
    formula: str
    data_window: str
    # value is float, str ("not enough data" / "not yet measured"), or None
    value: Any
    numerator: int | None = None
    denominator: int | None = None
    note: str | None = None
    synthetic: bool = True


class MetricsResponse(BaseModel):
    """Response envelope for GET /api/v1/metrics."""

    metrics: list[MetricItem]
    synthetic: bool = True
