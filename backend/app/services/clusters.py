"""Cluster query, scoping, evidence, and review services."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import exists, func
from sqlalchemy.orm import Session, aliased

from app.core.config import get_settings
from app.core.dependencies import get_officer_scope_filter, get_supervisor_scope_filter
from app.core.errors import AppError
from app.models.enums import ClusterStatus, ReviewDecision, UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User
from app.models.orm.workflow import Review
from app.models.schemas.clusters import (
    ClusterDetailResponse,
    ClusterItem,
    ClusterListResponse,
    EvidenceItem,
    EvidenceListResponse,
    ReviewCreateRequest,
    ReviewItem,
    TimelinePoint,
)
from app.services.audit import build_audit_entry
from app.services.redaction import redact_pii

MAX_TIMELINE_POINTS = 500
_VALID_SORTS = frozenset(
    {
        "impact_desc",
        "size_desc",
        "repeat_rate_desc",
        "confidence_asc",
        "last_seen_desc",
    }
)


def _english_label(bilingual_label: str) -> str:
    return bilingual_label.split(" / ", 1)[0].strip()


def _officer_district_exists(district: str):
    return exists().where(
        Complaint.cluster_id == Cluster.id,
        Complaint.district == district,
    )


def _apply_scope_filter(query, user: User):
    if user.role == UserRole.ADMIN.value:
        return query
    if user.role == UserRole.OFFICER.value:
        scope = get_officer_scope_filter(user)
        return query.filter(_officer_district_exists(scope["district"]))
    if user.role == UserRole.SUPERVISOR.value:
        scope = get_supervisor_scope_filter(user)
        return query.filter(Cluster.department_id == scope["department_id"])
    raise AppError(code="FORBIDDEN", message="Invalid role scope", status_code=403)


def _latest_review_subquery(db: Session):
    """Subquery returning (cluster_id, decision) for the latest review per cluster."""
    rn = (
        func.row_number()
        .over(partition_by=Review.cluster_id, order_by=Review.created_at.desc())
        .label("rn")
    )
    ranked = db.query(
        Review.cluster_id.label("cluster_id"),
        Review.decision.label("decision"),
        rn,
    ).subquery()
    return aliased(
        db.query(ranked.c.cluster_id, ranked.c.decision)
        .filter(ranked.c.rn == 1)
        .subquery()
    )


def _to_cluster_item(
    cluster: Cluster,
    dept_name: str,
    cat_name: str,
    rc_label: str,
    latest_decision: str | None,
    low_conf_threshold: float,
) -> ClusterItem:
    rep = float(cluster.repeat_rate or 0.0)
    conf = float(cluster.confidence or 0.0)
    return ClusterItem(
        id=cluster.id,
        department=dept_name,
        category=cat_name,
        location_level=cluster.location_level,
        district=cluster.district,
        block=cluster.block,
        ward=cluster.ward,
        size=cluster.size,
        repeat_rate=rep,
        reopen_rate=float(cluster.reopen_rate or 0.0),
        fast_close_return_rate=float(cluster.fast_close_return_rate or 0.0),
        impact=round(float(cluster.size) * rep, 4),
        root_cause_code=cluster.root_cause_code or "",
        root_cause_label=_english_label(rc_label),
        confidence=conf,
        low_confidence=conf < low_conf_threshold,
        source=cluster.source or "",
        status=cluster.status,
        first_seen=cluster.first_seen,
        last_seen=cluster.last_seen,
        latest_review_decision=latest_decision,
    )


def list_clusters(
    db: Session,
    *,
    user: User,
    limit: int = 20,
    offset: int = 0,
    sort: str = "impact_desc",
    department_id: uuid.UUID | None = None,
    district: str | None = None,
    root_cause_code: str | None = None,
    status: str | None = None,
) -> ClusterListResponse:
    if sort not in _VALID_SORTS:
        raise AppError(
            code="INVALID_SORT",
            message=f"Unsupported sort parameter: {sort}",
            status_code=400,
        )

    settings = get_settings()
    latest_rev = _latest_review_subquery(db)

    query = (
        db.query(
            Cluster,
            Department.name,
            Category.name,
            RootCause.label,
            latest_rev.c.decision,
        )
        .join(Department, Cluster.department_id == Department.id)
        .join(Category, Cluster.category_id == Category.id)
        .join(RootCause, Cluster.root_cause_code == RootCause.code)
        .outerjoin(latest_rev, Cluster.id == latest_rev.c.cluster_id)
    )
    query = _apply_scope_filter(query, user)

    if department_id is not None:
        query = query.filter(Cluster.department_id == department_id)
    if district is not None:
        query = query.filter(_officer_district_exists(district))
    if root_cause_code is not None:
        query = query.filter(Cluster.root_cause_code == root_cause_code)
    if status is not None:
        query = query.filter(Cluster.status == status)

    total = query.count()

    impact_expr = Cluster.size * Cluster.repeat_rate
    order_map = {
        "impact_desc": (impact_expr.desc(), Cluster.size.desc(), Cluster.id.asc()),
        "size_desc": (Cluster.size.desc(), Cluster.id.asc()),
        "repeat_rate_desc": (Cluster.repeat_rate.desc(), Cluster.id.asc()),
        "confidence_asc": (Cluster.confidence.asc(), Cluster.id.asc()),
        "last_seen_desc": (Cluster.last_seen.desc(), Cluster.id.asc()),
    }
    rows = query.order_by(*order_map[sort]).offset(offset).limit(limit).all()

    items = [
        _to_cluster_item(
            cl,
            dept_name,
            cat_name,
            rc_label,
            latest_dec,
            settings.LOW_CONFIDENCE_THRESHOLD,
        )
        for cl, dept_name, cat_name, rc_label, latest_dec in rows
    ]
    return ClusterListResponse(items=items, total=total, limit=limit, offset=offset)


def _get_scoped_cluster_row(
    db: Session, cluster_id: uuid.UUID, user: User
) -> tuple[Cluster, str, str, str, str]:
    query = (
        db.query(
            Cluster,
            Department.name,
            Category.name,
            RootCause.label,
            RootCause.description,
        )
        .join(Department, Cluster.department_id == Department.id)
        .join(Category, Cluster.category_id == Category.id)
        .join(RootCause, Cluster.root_cause_code == RootCause.code)
        .filter(Cluster.id == cluster_id)
    )
    query = _apply_scope_filter(query, user)
    row = query.first()
    if row is None:
        raise AppError(code="NOT_FOUND", message="Cluster not found", status_code=404)
    return row


def _parse_evidence_uuids(raw_ids: list | None) -> list[uuid.UUID]:
    out: list[uuid.UUID] = []
    for item in raw_ids or []:
        try:
            out.append(uuid.UUID(str(item)))
        except ValueError:
            continue
    return out


def get_cluster_detail(
    db: Session, *, cluster_id: uuid.UUID, user: User
) -> ClusterDetailResponse:
    settings = get_settings()
    cl, dept_name, cat_name, rc_label, rc_desc = _get_scoped_cluster_row(
        db, cluster_id, user
    )

    review_rows = (
        db.query(Review, User.role)
        .join(User, Review.officer_id == User.id)
        .filter(Review.cluster_id == cl.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    reviews = [
        ReviewItem(
            decision=rev.decision,
            edited_code=rev.edited_code,
            note=rev.note,
            created_at=rev.created_at,
            reviewer_role=role,
        )
        for rev, role in review_rows
    ]
    latest_dec = reviews[0].decision if reviews else None

    evidence_uuids = _parse_evidence_uuids(cl.evidence_ids)
    evidence_total = len(evidence_uuids)
    if user.role == UserRole.OFFICER.value and evidence_uuids:
        officer_dist = get_officer_scope_filter(user)["district"]
        evidence_visible = (
            db.query(Complaint.id)
            .filter(
                Complaint.id.in_(evidence_uuids),
                Complaint.cluster_id == cl.id,
                Complaint.district == officer_dist,
            )
            .count()
        )
    else:
        evidence_visible = evidence_total

    tl_query = db.query(
        Complaint.created_at,
        Complaint.closed_at,
        Complaint.status,
        Complaint.is_repeat,
    ).filter(Complaint.cluster_id == cl.id)
    if user.role == UserRole.OFFICER.value:
        officer_dist = get_officer_scope_filter(user)["district"]
        tl_query = tl_query.filter(Complaint.district == officer_dist)

    tl_rows = (
        tl_query.order_by(Complaint.created_at.desc())
        .limit(MAX_TIMELINE_POINTS + 1)
        .all()
    )
    truncated = len(tl_rows) > MAX_TIMELINE_POINTS
    tl_rows = list(reversed(tl_rows[:MAX_TIMELINE_POINTS]))
    timeline = [
        TimelinePoint(
            created_at=created_at,
            closed_at=closed_at,
            status=status,
            is_repeat=is_repeat,
        )
        for created_at, closed_at, status, is_repeat in tl_rows
    ]

    base_item = _to_cluster_item(
        cl,
        dept_name,
        cat_name,
        rc_label,
        latest_dec,
        settings.LOW_CONFIDENCE_THRESHOLD,
    )
    return ClusterDetailResponse(
        **base_item.model_dump(),
        summary=cl.summary or "",
        root_cause_description=rc_desc,
        evidence_total=evidence_total,
        evidence_visible=evidence_visible,
        reviews=reviews,
        timeline=timeline,
        timeline_truncated=truncated,
    )


def list_cluster_evidence(
    db: Session,
    *,
    cluster_id: uuid.UUID,
    user: User,
    limit: int = 10,
    offset: int = 0,
) -> EvidenceListResponse:
    cl, *_ = _get_scoped_cluster_row(db, cluster_id, user)
    evidence_uuids = _parse_evidence_uuids(cl.evidence_ids)
    total = len(evidence_uuids)
    if not evidence_uuids:
        return EvidenceListResponse(items=[], total=0, visible=0, limit=limit, offset=offset)

    query = db.query(Complaint).filter(
        Complaint.id.in_(evidence_uuids),
        Complaint.cluster_id == cl.id,
    )
    if user.role == UserRole.OFFICER.value:
        officer_dist = get_officer_scope_filter(user)["district"]
        query = query.filter(Complaint.district == officer_dist)

    visible = query.count()
    rows = (
        query.order_by(Complaint.created_at.desc(), Complaint.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = [
        EvidenceItem(
            id=c.id,
            text_redacted=c.text_redacted,
            language=c.language,
            created_at=c.created_at,
            closed_at=c.closed_at,
            status=c.status,
            ward=c.ward,
        )
        for c in rows
    ]
    return EvidenceListResponse(
        items=items,
        total=total,
        visible=visible,
        limit=limit,
        offset=offset,
    )


def create_cluster_review(
    db: Session,
    *,
    cluster_id: uuid.UUID,
    user: User,
    payload: ReviewCreateRequest,
) -> ReviewItem:
    if payload.decision == ReviewDecision.EDITED and payload.edited_code is None:
        raise AppError(
            code="VALIDATION_ERROR",
            message="edited_code is required when decision is edited",
            status_code=400,
        )
    if payload.decision != ReviewDecision.EDITED and payload.edited_code is not None:
        raise AppError(
            code="VALIDATION_ERROR",
            message="edited_code is only allowed when decision is edited",
            status_code=400,
        )

    cl, *_ = _get_scoped_cluster_row(db, cluster_id, user)

    redacted_note: str | None = None
    if payload.note is not None:
        stripped = payload.note.strip()
        if stripped:
            redacted_note, _ = redact_pii(stripped)

    now = datetime.now(UTC)
    review = Review(
        cluster_id=cl.id,
        officer_id=user.id,
        decision=payload.decision.value,
        edited_code=payload.edited_code.value if payload.edited_code else None,
        note=redacted_note,
        created_at=now,
    )
    db.add(review)

    if cl.status == ClusterStatus.NEW.value:
        cl.status = ClusterStatus.REVIEWED.value

    db.add(
        build_audit_entry(
            actor_id=user.id,
            action="cluster.review.created",
            entity="clusters",
            entity_id=str(cl.id),
            output_snapshot={
                "cluster_id": str(cl.id),
                "decision": review.decision,
                "edited_code": review.edited_code,
            },
            timestamp=now,
        )
    )
    db.commit()
    db.refresh(review)

    return ReviewItem(
        decision=review.decision,
        edited_code=review.edited_code,
        note=review.note,
        created_at=review.created_at,
        reviewer_role=user.role,
    )
