"""Pipeline API router: trigger embed+cluster run and list run records."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import UserRole
from app.models.orm.ops import PipelineRun
from app.models.orm.users import User
from app.models.schemas.pipeline import (
    PipelineExecutionResponse,
    PipelineRunListResponse,
    PipelineRunResponse,
)
from app.services.pipeline import run_pipeline

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


@router.post("/run", response_model=PipelineExecutionResponse)
def trigger_pipeline_run(
    current_user: User = Depends(require_role(UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> PipelineExecutionResponse:
    summary = run_pipeline(
        db=db,
        triggered_by=current_user.id,
        actor_id=current_user.id,
        department_id=current_user.department_scope,
    )
    return PipelineExecutionResponse(
        run=PipelineRunResponse.model_validate(summary.run),
        block_count=summary.block_count,
        largest_block_size=summary.largest_block_size,
        cache_hits=summary.cache_hits,
        cache_misses=summary.cache_misses,
        llm_clusters=summary.llm_clusters,
        rules_clusters=summary.rules_clusters,
    )


@router.get("/runs", response_model=PipelineRunListResponse)
def list_pipeline_runs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_role(UserRole.SUPERVISOR, UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> PipelineRunListResponse:
    query = db.query(PipelineRun)
    if current_user.role == UserRole.SUPERVISOR.value:
        # pipeline_runs has no department_id column; scope via triggering user's department_scope
        query = query.join(User, PipelineRun.triggered_by == User.id).filter(
            User.department_scope == current_user.department_scope
        )

    total = query.count()
    items = (
        query.order_by(PipelineRun.started_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return PipelineRunListResponse(
        items=[PipelineRunResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
