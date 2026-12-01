"""Scoped metrics service. All operational metrics are scoped to the requesting user."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.enums import UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.users import User
from app.models.orm.workflow import Alert, Intervention, Review
from app.models.schemas.metrics import MetricItem, MetricsResponse

_REPO_ROOT = Path(__file__).resolve().parents[4]
_EVAL_FILE = _REPO_ROOT / "docs" / "evidence" / "rootcause_eval_tfidf.json"


def _scope_cluster_stmt(stmt, user: User):
    if user.role == UserRole.ADMIN.value:
        return stmt
    if user.role == UserRole.SUPERVISOR.value:
        if not user.department_scope:
            raise AppError(
                code="FORBIDDEN", message="Supervisor has no department scope",
                status_code=403,
            )
        return stmt.where(Cluster.department_id == user.department_scope)
    if user.role == UserRole.OFFICER.value:
        if not user.district_scope:
            raise AppError(
                code="FORBIDDEN", message="Officer has no district scope",
                status_code=403,
            )
        return stmt.where(
            exists().where(
                Complaint.cluster_id == Cluster.id,
                Complaint.district == user.district_scope,
            )
        )
    raise AppError(code="FORBIDDEN", message="Invalid role scope", status_code=403)


def _scope_complaint_stmt(stmt, user: User):
    if user.role == UserRole.ADMIN.value:
        return stmt
    if user.role == UserRole.SUPERVISOR.value:
        if not user.department_scope:
            raise AppError(
                code="FORBIDDEN", message="Supervisor has no department scope",
                status_code=403,
            )
        return stmt.where(Complaint.department_id == user.department_scope)
    if user.role == UserRole.OFFICER.value:
        if not user.district_scope:
            raise AppError(
                code="FORBIDDEN", message="Officer has no district scope",
                status_code=403,
            )
        return stmt.where(Complaint.district == user.district_scope)
    raise AppError(code="FORBIDDEN", message="Invalid role scope", status_code=403)


def _read_classification_agreement() -> tuple[float | str, str]:
    if not _EVAL_FILE.exists():
        return (
            "not yet measured",
            "Eval output file not found — run eval/rootcause_eval.py first. "
            "Clustering: tfidf.",
        )
    try:
        data = json.loads(_EVAL_FILE.read_text(encoding="utf-8"))
        value = float(data["overall_agreement"])
        caveat = data.get("caveat", "")
        method = data.get("method", "tfidf")
        n = int(data.get("evaluated_clusters", 0))
        return value, f"System-wide synthetic evaluation: {method}, {n} clusters. {caveat}"
    except Exception:  # noqa: BLE001
        return "not yet measured", "Could not read eval file."


def _metric(
    name: str,
    formula: str,
    numerator: int,
    denominator: int,
    note: str | None = None,
) -> MetricItem:
    common = {"formula": formula, "synthetic": True}
    if denominator == 0:
        return MetricItem(
            name=name,
            **common,
            data_window="All time (synthetic; user scope)",
            value="not enough data",
            numerator=0,
            denominator=0,
            note=note or "No records in scope.",
        )
    return MetricItem(
        name=name,
        **common,
        data_window="All time (synthetic; user scope)",
        value=round(numerator / denominator, 4),
        numerator=numerator,
        denominator=denominator,
        note=note,
    )


def _review_acceptance(db: Session, user: User) -> MetricItem:
    total_stmt = select(func.count(Review.id)).join(
        Cluster, Review.cluster_id == Cluster.id
    )
    accepted_stmt = (
        select(func.count(Review.id))
        .join(Cluster, Review.cluster_id == Cluster.id)
        .where(Review.decision.in_(["accepted", "edited"]))
    )
    total = db.scalar(_scope_cluster_stmt(total_stmt, user)) or 0
    accepted = db.scalar(_scope_cluster_stmt(accepted_stmt, user)) or 0
    return _metric(
        "Review acceptance rate", "(accepted + edited) / all reviews", accepted, total
    )


def _repeat_rate(db: Session, user: User) -> MetricItem:
    total_stmt = select(func.count(Complaint.id))
    repeat_stmt = select(func.count(Complaint.id)).where(
        Complaint.is_repeat.is_(True)
    )
    total = db.scalar(_scope_complaint_stmt(total_stmt, user)) or 0
    repeats = db.scalar(_scope_complaint_stmt(repeat_stmt, user)) or 0
    return _metric(
        "Repeat complaint rate", "is_repeat complaints / total complaints", repeats, total
    )


def _action_closure_rate(db: Session, user: User) -> MetricItem:
    total_stmt = select(func.count(Intervention.id)).join(
        Cluster, Intervention.cluster_id == Cluster.id
    )
    done_stmt = (
        select(func.count(Intervention.id))
        .join(Cluster, Intervention.cluster_id == Cluster.id)
        .where(Intervention.status == "done")
    )
    total = db.scalar(_scope_cluster_stmt(total_stmt, user)) or 0
    done = db.scalar(_scope_cluster_stmt(done_stmt, user)) or 0
    return _metric(
        "Action closure rate", "done interventions / created interventions", done, total
    )


def _time_to_identify(db: Session, user: User) -> MetricItem:
    stmt = (
        select(
            Cluster.id,
            Cluster.first_seen,
            func.min(Alert.created_at).label("first_alert"),
        )
        .join(Alert, Alert.cluster_id == Cluster.id)
        .group_by(Cluster.id, Cluster.first_seen)
    )
    rows = db.execute(_scope_cluster_stmt(stmt, user)).all()
    formula = "mean(first_alert.created_at − cluster.first_seen) in days"
    data_window = "All time (synthetic; user scope)"
    if not rows:
        return MetricItem(
            name="Time to identify emerging issue",
            formula=formula,
            data_window=data_window,
            value="not enough data",
            numerator=None,
            denominator=None,
            note="No clusters with alerts in scope.",
            synthetic=True,
        )
    total_days = sum(
        (row.first_alert - row.first_seen).total_seconds() / 86400 for row in rows
    )
    mean_days = round(total_days / len(rows), 2)
    return MetricItem(
        name="Time to identify emerging issue",
        formula=formula,
        data_window=data_window,
        value=mean_days,
        numerator=len(rows),
        denominator=None,
        note=f"Computed over {len(rows)} clusters in scope.",
        synthetic=True,
    )


def _classification_agreement() -> MetricItem:
    value, note = _read_classification_agreement()
    return MetricItem(
        name="Classification agreement (rules, synthetic)",
        formula="correct root-cause assignments / evaluated clusters",
        data_window="System-wide synthetic evaluation (tfidf path)",
        value=value,
        numerator=None,
        denominator=None,
        note=note,
        synthetic=True,
    )


def compute_metrics(db: Session, user: User) -> MetricsResponse:
    """Compute operational metrics using the current user's district/department scope."""
    return MetricsResponse(
        metrics=[
            _classification_agreement(),
            _review_acceptance(db, user),
            _repeat_rate(db, user),
            _action_closure_rate(db, user),
            _time_to_identify(db, user),
        ],
        synthetic=True,
    )
