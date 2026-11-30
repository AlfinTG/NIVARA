"""Intervention measurement, creation, listing, and status transition services."""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.enums import (
    ClusterStatus,
    InterventionStatus,
    ReviewDecision,
    RootCauseCode,
    UserRole,
)
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.reference import Category, Department
from app.models.orm.users import User
from app.models.orm.workflow import Intervention, Review
from app.models.schemas.interventions import (
    ActionTemplateResponse,
    InterventionCreateRequest,
    InterventionListResponse,
    InterventionResponse,
    MeasurementNote,
    SuggestedActionsResponse,
)
from app.services.audit import build_audit_entry
from app.services.clusters import _apply_scope_filter, _get_scoped_cluster_row
from app.services.redaction import redact_pii
from app.services.signals import SignalComplaintInput
from app.services.templates import get_templates_for_cause

_ALLOWED_TRANSITIONS: dict[tuple[str, str], frozenset[str]] = {
    (
        InterventionStatus.PROPOSED.value,
        InterventionStatus.ACCEPTED.value,
    ): frozenset({UserRole.SUPERVISOR.value}),
    (
        InterventionStatus.PROPOSED.value,
        InterventionStatus.DROPPED.value,
    ): frozenset({UserRole.OFFICER.value, UserRole.SUPERVISOR.value}),
    (
        InterventionStatus.ACCEPTED.value,
        InterventionStatus.IN_PROGRESS.value,
    ): frozenset({UserRole.OFFICER.value, UserRole.SUPERVISOR.value}),
    (
        InterventionStatus.IN_PROGRESS.value,
        InterventionStatus.DONE.value,
    ): frozenset({UserRole.OFFICER.value, UserRole.SUPERVISOR.value}),
    (
        InterventionStatus.ACCEPTED.value,
        InterventionStatus.DROPPED.value,
    ): frozenset({UserRole.SUPERVISOR.value}),
    (
        InterventionStatus.IN_PROGRESS.value,
        InterventionStatus.DROPPED.value,
    ): frozenset({UserRole.SUPERVISOR.value}),
}


def _as_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


@dataclass(frozen=True)
class BeforeAfterRepeatRates:
    """Measured baseline and post repeat rates with window complaint counts."""

    baseline_repeat_rate: float | None
    post_repeat_rate: float | None
    baseline_count: int
    post_count: int


def window_repeat_rate(
    complaints: Sequence[SignalComplaintInput],
    is_repeat_by_id: dict[Any, bool],
    *,
    start: datetime,
    end: datetime,
) -> tuple[float | None, int]:
    """Compute repeat rate among complaints created in [start, end).

    Returns (None, 0) when no complaints fall in the window.
    """
    start_utc = _as_utc(start)
    end_utc = _as_utc(end)
    in_window = [c for c in complaints if start_utc <= _as_utc(c.created_at) < end_utc]
    if not in_window:
        return None, 0
    repeats = sum(1 for c in in_window if is_repeat_by_id.get(c.id, False))
    return repeats / len(in_window), len(in_window)


def measure_before_after_repeat_rates(
    complaints: Sequence[SignalComplaintInput],
    is_repeat_by_id: dict[Any, bool],
    *,
    intervention_date: datetime,
    window_weeks: int,
) -> BeforeAfterRepeatRates:
    """Measure equal-width baseline [D - W, D) and post [D, D + W) repeat rates."""
    delta = timedelta(weeks=window_weeks)
    baseline_rate, baseline_count = window_repeat_rate(
        complaints,
        is_repeat_by_id,
        start=intervention_date - delta,
        end=intervention_date,
    )
    post_rate, post_count = window_repeat_rate(
        complaints,
        is_repeat_by_id,
        start=intervention_date,
        end=intervention_date + delta,
    )
    return BeforeAfterRepeatRates(
        baseline_repeat_rate=baseline_rate,
        post_repeat_rate=post_rate,
        baseline_count=baseline_count,
        post_count=post_count,
    )


def _effective_cause_for_cluster(
    db: Session, cluster: Cluster
) -> tuple[RootCauseCode, str]:
    latest_review = (
        db.query(Review)
        .filter(Review.cluster_id == cluster.id)
        .order_by(Review.created_at.desc())
        .first()
    )
    if latest_review is not None:
        if latest_review.decision == ReviewDecision.REJECTED.value:
            return RootCauseCode.OTHER_UNCLEAR, "rejected_fallback"
        if (
            latest_review.decision == ReviewDecision.EDITED.value
            and latest_review.edited_code
        ):
            return RootCauseCode(latest_review.edited_code), "officer_edit"
    rc_val = cluster.root_cause_code or RootCauseCode.OTHER_UNCLEAR.value
    return RootCauseCode(rc_val), "ai_hypothesis"


def _cluster_label(cluster: Cluster, dept_name: str, cat_name: str) -> str:
    area_code = cluster.ward or cluster.block or cluster.district or "Unspecified"
    return f"{dept_name} — {cat_name} ({cluster.location_level}: {area_code})"


def _compute_measurement_note(inv: Intervention) -> MeasurementNote:
    if inv.post_repeat_rate is not None:
        return "measured"
    if inv.status == InterventionStatus.DROPPED.value:
        return "not_applicable"
    if inv.baseline_repeat_rate is not None:
        return "baseline_only_pending_data"
    return "not_applicable"


def _to_intervention_response(
    inv: Intervention,
    cluster: Cluster,
    dept_name: str,
    cat_name: str,
    creator_role: str,
) -> InterventionResponse:
    return InterventionResponse(
        id=inv.id,
        cluster_id=inv.cluster_id,
        cluster_label=_cluster_label(cluster, dept_name, cat_name),
        action_text=inv.action_text,
        owner_role=inv.owner_role,
        status=InterventionStatus(inv.status),
        due_date=inv.due_date,
        created_at=inv.created_at,
        closed_at=inv.closed_at,
        baseline_repeat_rate=inv.baseline_repeat_rate,
        baseline_window_count=inv.baseline_window_count,
        post_repeat_rate=inv.post_repeat_rate,
        post_window_count=inv.post_window_count,
        measurement_note=_compute_measurement_note(inv),
        creator_role=creator_role,
    )


def get_suggested_actions(
    db: Session, *, cluster_id: uuid.UUID, user: User
) -> SuggestedActionsResponse:
    cl, *_ = _get_scoped_cluster_row(db, cluster_id, user)
    effective_code, origin = _effective_cause_for_cluster(db, cl)
    templates = [
        ActionTemplateResponse(
            template_id=t.template_id,
            action_text=t.action_text,
            owner_role=t.owner_role,
            suggested_due_days=t.suggested_due_days,
        )
        for t in get_templates_for_cause(effective_code)
    ]
    return SuggestedActionsResponse(
        cluster_id=cl.id,
        effective_root_cause_code=effective_code,
        cause_origin=origin,  # type: ignore[arg-type]
        templates=templates,
    )


def _load_cluster_signal_inputs(
    db: Session, cluster_id: uuid.UUID
) -> tuple[list[SignalComplaintInput], dict[Any, bool], datetime | None]:
    rows = db.query(Complaint).filter(Complaint.cluster_id == cluster_id).all()
    if not rows:
        return [], {}, None
    inputs = [
        SignalComplaintInput(
            id=c.id,
            cluster_id=c.cluster_id,
            category_id=c.category_id,
            created_at=c.created_at,
            closed_at=c.closed_at,
            reopen_count=c.reopen_count,
        )
        for c in rows
    ]
    is_rep = {c.id: c.is_repeat for c in rows}
    as_of_data = max(_as_utc(c.created_at) for c in rows)
    return inputs, is_rep, as_of_data


def create_intervention(
    db: Session, *, user: User, payload: InterventionCreateRequest
) -> InterventionResponse:
    if payload.due_date is not None and payload.due_date < datetime.now(UTC).date():
        raise AppError(
            code="INVALID_DUE_DATE",
            message="due_date cannot be before today",
            status_code=400,
        )

    cl, dept_name, cat_name, *_ = _get_scoped_cluster_row(db, payload.cluster_id, user)

    if payload.template_id is not None:
        effective_code, _ = _effective_cause_for_cluster(db, cl)
        valid_ids = {t.template_id for t in get_templates_for_cause(effective_code)}
        if payload.template_id not in valid_ids:
            raise AppError(
                code="INVALID_TEMPLATE_ID",
                message="template_id does not match the cluster's effective root cause",
                status_code=400,
            )

    clean_action, _ = redact_pii(payload.action_text.strip())
    clean_owner, _ = redact_pii(payload.owner_role.strip())
    if not clean_action or not clean_owner:
        raise AppError(
            code="VALIDATION_ERROR",
            message="action_text and owner_role must not be empty",
            status_code=400,
        )

    settings = get_settings()
    sig_inputs, is_rep, as_of_data = _load_cluster_signal_inputs(db, cl.id)
    baseline_rate: float | None = None
    baseline_count: int | None = None
    if as_of_data is not None:
        delta = timedelta(weeks=settings.INTERVENTION_WINDOW_WEEKS)
        rate, cnt = window_repeat_rate(
            sig_inputs,
            is_rep,
            start=as_of_data - delta,
            end=as_of_data + timedelta(microseconds=1),
        )
        if cnt > 0:
            baseline_rate = rate
            baseline_count = cnt

    now = datetime.now(UTC)
    inv = Intervention(
        cluster_id=cl.id,
        action_text=clean_action,
        owner_role=clean_owner,
        status=InterventionStatus.PROPOSED.value,
        due_date=payload.due_date,
        created_by=user.id,
        created_at=now,
        closed_at=None,
        baseline_repeat_rate=baseline_rate,
        baseline_window_count=baseline_count,
        post_repeat_rate=None,
        post_window_count=None,
    )
    db.add(inv)
    db.flush()

    db.add(
        build_audit_entry(
            actor_id=user.id,
            action="intervention.created",
            entity="interventions",
            entity_id=str(inv.id),
            output_snapshot={
                "intervention_id": str(inv.id),
                "cluster_id": str(cl.id),
                "status": inv.status,
                "baseline_repeat_rate": baseline_rate,
                "baseline_window_count": baseline_count,
            },
            timestamp=now,
        )
    )
    db.commit()
    db.refresh(inv)
    return _to_intervention_response(inv, cl, dept_name, cat_name, user.role)


def list_interventions(
    db: Session,
    *,
    user: User,
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    cluster_id: uuid.UUID | None = None,
) -> InterventionListResponse:
    query = (
        db.query(Intervention, Cluster, Department.name, Category.name, User.role)
        .join(Cluster, Intervention.cluster_id == Cluster.id)
        .join(Department, Cluster.department_id == Department.id)
        .join(Category, Cluster.category_id == Category.id)
        .join(User, Intervention.created_by == User.id)
    )
    query = _apply_scope_filter(query, user)

    if status is not None:
        query = query.filter(Intervention.status == status)
    if cluster_id is not None:
        query = query.filter(Intervention.cluster_id == cluster_id)

    total = query.count()
    rows = (
        query.order_by(Intervention.created_at.desc(), Intervention.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = [
        _to_intervention_response(inv, cl, dept_name, cat_name, creator_role)
        for inv, cl, dept_name, cat_name, creator_role in rows
    ]
    return InterventionListResponse(items=items, total=total, limit=limit, offset=offset)


def transition_intervention_status(
    db: Session,
    *,
    intervention_id: uuid.UUID,
    user: User,
    new_status: InterventionStatus,
    expected_from_status: str | None = None,
) -> InterventionResponse:
    query = (
        db.query(Intervention, Cluster, Department.name, Category.name, User.role)
        .join(Cluster, Intervention.cluster_id == Cluster.id)
        .join(Department, Cluster.department_id == Department.id)
        .join(Category, Cluster.category_id == Category.id)
        .join(User, Intervention.created_by == User.id)
        .filter(Intervention.id == intervention_id)
    )
    query = _apply_scope_filter(query, user)
    row = query.first()
    if row is None:
        raise AppError(code="NOT_FOUND", message="Intervention not found", status_code=404)

    inv, cl, dept_name, cat_name, creator_role = row
    from_status = expected_from_status if expected_from_status is not None else inv.status
    to_status = new_status.value

    allowed_roles = _ALLOWED_TRANSITIONS.get((from_status, to_status))
    if allowed_roles is None:
        raise AppError(
            code="INVALID_TRANSITION",
            message=f"Cannot transition intervention from {from_status} to {to_status}",
            status_code=400,
        )
    if user.role not in allowed_roles:
        raise AppError(
            code="FORBIDDEN",
            message="You do not have permission to perform this status transition",
            status_code=403,
        )

    now = datetime.now(UTC)
    closed_at: datetime | None = inv.closed_at
    post_rate: float | None = inv.post_repeat_rate
    post_count: int | None = inv.post_window_count

    if to_status == InterventionStatus.DONE.value:
        closed_at = now
        settings = get_settings()
        sig_inputs, is_rep, as_of_data = _load_cluster_signal_inputs(db, cl.id)
        window_end = now + timedelta(weeks=settings.INTERVENTION_WINDOW_WEEKS)
        if as_of_data is not None and as_of_data >= window_end:
            rate, cnt = window_repeat_rate(sig_inputs, is_rep, start=now, end=window_end)
            if cnt > 0:
                post_rate = rate
                post_count = cnt
            else:
                post_rate = None
                post_count = None
        else:
            post_rate = None
            post_count = None
    elif to_status == InterventionStatus.DROPPED.value:
        closed_at = now
        post_rate = None
        post_count = None

    updated = (
        db.query(Intervention)
        .filter(Intervention.id == inv.id, Intervention.status == from_status)
        .update(
            {
                Intervention.status: to_status,
                Intervention.closed_at: closed_at,
                Intervention.post_repeat_rate: post_rate,
                Intervention.post_window_count: post_count,
            },
            synchronize_session=False,
        )
    )
    if updated == 0:
        db.rollback()
        raise AppError(
            code="STATUS_CHANGED",
            message="Intervention status was changed concurrently; please refresh.",
            status_code=409,
        )

    if to_status == InterventionStatus.ACCEPTED.value and cl.status in (
        ClusterStatus.NEW.value,
        ClusterStatus.REVIEWED.value,
    ):
        cl.status = ClusterStatus.ACTIONED.value

    db.add(
        build_audit_entry(
            actor_id=user.id,
            action="intervention.status_changed",
            entity="interventions",
            entity_id=str(inv.id),
            output_snapshot={
                "intervention_id": str(inv.id),
                "cluster_id": str(cl.id),
                "from_status": from_status,
                "to_status": to_status,
                "baseline_repeat_rate": inv.baseline_repeat_rate,
                "baseline_window_count": inv.baseline_window_count,
                "post_repeat_rate": post_rate,
                "post_window_count": post_count,
            },
            timestamp=now,
        )
    )
    db.commit()
    db.expire_all()
    refreshed = db.query(Intervention).filter(Intervention.id == inv.id).one()
    return _to_intervention_response(refreshed, cl, dept_name, cat_name, creator_role)
