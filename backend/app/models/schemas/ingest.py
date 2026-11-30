"""Pydantic schemas for CSV ingest and row-level error reporting."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RowError(BaseModel):
    """Row-level validation error. Never contains raw cell values."""

    line: int = Field(..., ge=1)
    column: str
    reason_code: str


class IngestReport(BaseModel):
    """Summary returned after processing a complaint CSV upload."""

    accepted: int = Field(..., ge=0)
    rejected: int = Field(..., ge=0)
    duplicates: int = Field(..., ge=0)
    row_errors: list[RowError] = Field(default_factory=list)
    row_errors_truncated: bool = False
    counts_by_language: dict[str, int] = Field(default_factory=dict)
    pii_counts: dict[str, int] = Field(default_factory=dict)
