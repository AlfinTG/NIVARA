"""Pydantic schemas for pipeline execution and run history."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PipelineRunResponse(BaseModel):
    """Serialized pipeline_runs record."""

    id: uuid.UUID
    started_at: datetime
    finished_at: datetime | None = None
    status: str
    triggered_by: uuid.UUID
    complaints_processed: int
    clusters_written: int
    embedding_method: str
    llm_clusters: int
    rules_clusters: int
    config_snapshot: dict[str, Any]
    library_versions: dict[str, Any]
    error_code: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PipelineExecutionResponse(BaseModel):
    """Response returned by POST /api/v1/pipeline/run."""

    run: PipelineRunResponse
    block_count: int = Field(..., ge=0)
    largest_block_size: int = Field(..., ge=0)
    cache_hits: int = Field(..., ge=0)
    cache_misses: int = Field(..., ge=0)
    llm_clusters: int = Field(..., ge=0)
    rules_clusters: int = Field(..., ge=0)


class PipelineRunListResponse(BaseModel):
    """Paginated list of pipeline runs."""

    items: list[PipelineRunResponse]
    total: int
    limit: int
    offset: int
