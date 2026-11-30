"""Clusters API router: list, detail, evidence, and officer/supervisor reviews."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_role
from app.models.enums import ClusterStatus, RootCauseCode, UserRole
from app.models.orm.users import User
from app.models.schemas.clusters import (
    ClusterDetailResponse,
    ClusterListResponse,
    EvidenceListResponse,
    ReviewCreateRequest,
    ReviewItem,
)
from app.models.schemas.interventions import SuggestedActionsResponse
from app.services.clusters import (
    create_cluster_review,
    get_cluster_detail,
    list_cluster_evidence,
    list_clusters,
)
from app.services.interventions import get_suggested_actions

router = APIRouter(prefix="/clusters", tags=["clusters"])


@router.get("", response_model=ClusterListResponse)
def get_clusters(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    sort: str = Query(default="impact_desc"),
    department_id: uuid.UUID | None = Query(default=None),
    district: str | None = Query(default=None),
    root_cause_code: RootCauseCode | None = Query(default=None),
    status: ClusterStatus | None = Query(default=None),
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ClusterListResponse:
    return list_clusters(
        db,
        user=current_user,
        limit=limit,
        offset=offset,
        sort=sort,
        department_id=department_id,
        district=district,
        root_cause_code=root_cause_code.value if root_cause_code else None,
        status=status.value if status else None,
    )


@router.get("/{cluster_id}", response_model=ClusterDetailResponse)
def get_cluster(
    cluster_id: uuid.UUID,
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> ClusterDetailResponse:
    return get_cluster_detail(db, cluster_id=cluster_id, user=current_user)


@router.get("/{cluster_id}/evidence", response_model=EvidenceListResponse)
def get_cluster_evidence(
    cluster_id: uuid.UUID,
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(
        require_role(UserRole.OFFICER, UserRole.SUPERVISOR, UserRole.ADMIN)
    ),
    db: Session = Depends(get_db),
) -> EvidenceListResponse:
    return list_cluster_evidence(
        db, cluster_id=cluster_id, user=current_user, limit=limit, offset=offset
    )


@router.get("/{cluster_id}/suggested-actions", response_model=SuggestedActionsResponse)
def get_cluster_suggested_actions(
    cluster_id: uuid.UUID,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> SuggestedActionsResponse:
    return get_suggested_actions(db, cluster_id=cluster_id, user=current_user)


@router.post("/{cluster_id}/reviews", response_model=ReviewItem)
def post_cluster_review(
    cluster_id: uuid.UUID,
    payload: ReviewCreateRequest,
    current_user: User = Depends(require_role(UserRole.OFFICER, UserRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> ReviewItem:
    return create_cluster_review(
        db, cluster_id=cluster_id, user=current_user, payload=payload
    )
