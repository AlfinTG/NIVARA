"""Metrics service: compute the five system measures from the DB.

Classification agreement is read from an eval output file; it is never
computed or invented live.  When the file is absent the metric is returned
as "not yet measured".

All metrics always carry synthetic=True in the response.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.workflow import Alert, Intervention, Review
from app.models.schemas.metrics import MetricItem, MetricsResponse

# ---------------------------------------------------------------------------
# Eval file location: docs/evidence/ relative to the repo root.
# This service lives at backend/app/services/metrics.py, so repo root is
# four levels up.
# ---------------------------------------------------------------------------
_REPO_ROOT = Path(__file__).resolve().parents[4]
_EVAL_FILE = _REPO_ROOT / "docs" / "evidence" / "rootcause_eval_tfidf.json"


def _read_classification_agreement() -> tuple[float | str, str]:
    """Return (value, note) for the classification agreement metric.

    Returns the overall_agreement float when the file exists, or the string
    "not yet measured" when it does not.  The clustering method is included
    in the note.
    """
    if not _EVAL_FILE.exists():
        return "not yet measured", (
            "Eval output file not found — run eval/rootcause_eval.py first. "
            "Clustering: tfidf."
        )
    try:
        data = json.loads(_EVAL_FILE.read_text(encoding="utf-8"))
        value: float = float(data["overall_agreement"])
        caveat: str = data.get("caveat", "")
        method: str = data.get("method", "tfidf")
        n: int = int(data.get("evaluated_clusters", 0))
        note = (
            f"Clustering: {method}. Evaluated on {n} clusters (synthetic data). "
            f"{caveat}"
        )
        return value, note
    except Exception:  # noqa: BLE001
        return "not yet measured", "Could not read eval file."


def _review_acceptance(db: Session) -> MetricItem:
    """(accepted + edited) / all reviews."""
    total: int = db.scalar(select(func.count(Review.id))) or 0
    accepted: int = (
        db.scalar(
            select(func.count(Review.id)).where(
                Review.decision.in_(["accepted", "edited"])
            )
        )
        or 0
    )
    if total == 0:
        return MetricItem(
            name="Review acceptance rate",
            formula="(accepted + edited) / all reviews",
            data_window="All time (synthetic)",
            value="not enough data",
            numerator=0,
            denominator=0,
            note="No review records yet.",
            synthetic=True,
        )
    rate = round(accepted / total, 4)
    return MetricItem(
        name="Review acceptance rate",
        formula="(accepted + edited) / all reviews",
        data_window="All time (synthetic)",
        value=rate,
        numerator=accepted,
        denominator=total,
        note=None,
        synthetic=True,
    )


def _repeat_rate(db: Session) -> MetricItem:
    """is_repeat complaints / total complaints."""
    total: int = db.scalar(select(func.count(Complaint.id))) or 0
    repeats: int = (
        db.scalar(
            select(func.count(Complaint.id)).where(Complaint.is_repeat.is_(True))
        )
        or 0
    )
    if total == 0:
        return MetricItem(
            name="Repeat complaint rate",
            formula="is_repeat complaints / total complaints",
            data_window="All time (synthetic)",
            value="not enough data",
            numerator=0,
            denominator=0,
            note="No complaint records yet.",
            synthetic=True,
        )
    rate = round(repeats / total, 4)
    return MetricItem(
        name="Repeat complaint rate",
        formula="is_repeat complaints / total complaints",
        data_window="All time (synthetic)",
        value=rate,
        numerator=repeats,
        denominator=total,
        note=None,
        synthetic=True,
    )


def _action_closure_rate(db: Session) -> MetricItem:
    """done interventions / created interventions."""
    total: int = db.scalar(select(func.count(Intervention.id))) or 0
    done: int = (
        db.scalar(
            select(func.count(Intervention.id)).where(Intervention.status == "done")
        )
        or 0
    )
    if total == 0:
        return MetricItem(
            name="Action closure rate",
            formula="done interventions / created interventions",
            data_window="All time (synthetic)",
            value="not enough data",
            numerator=0,
            denominator=0,
            note="No intervention records yet.",
            synthetic=True,
        )
    rate = round(done / total, 4)
    return MetricItem(
        name="Action closure rate",
        formula="done interventions / created interventions",
        data_window="All time (synthetic)",
        value=rate,
        numerator=done,
        denominator=total,
        note=None,
        synthetic=True,
    )


def _time_to_identify(db: Session) -> MetricItem:
    """Mean days from cluster first_seen to first alert created_at.

    Only clusters that have at least one alert are included.
    """
    rows = db.execute(
        select(
            Cluster.id,
            Cluster.first_seen,
            func.min(Alert.created_at).label("first_alert"),
        )
        .join(Alert, Alert.cluster_id == Cluster.id)
        .group_by(Cluster.id, Cluster.first_seen)
    ).all()

    if not rows:
        return MetricItem(
            name="Time to identify emerging issue",
            formula="mean(first_alert.created_at − cluster.first_seen) in days",
            data_window="All time (synthetic)",
            value="not enough data",
            numerator=None,
            denominator=None,
            note="No clusters with alerts yet.",
            synthetic=True,
        )

    total_days = 0.0
    n = 0
    for row in rows:
        delta = row.first_alert - row.first_seen
        total_days += delta.total_seconds() / 86400
        n += 1

    mean_days = round(total_days / n, 2)
    return MetricItem(
        name="Time to identify emerging issue",
        formula="mean(first_alert.created_at − cluster.first_seen) in days",
        data_window="All time (synthetic)",
        value=mean_days,
        numerator=n,
        denominator=None,
        note=f"Computed over {n} clusters that have at least one alert (synthetic).",
        synthetic=True,
    )


def _classification_agreement() -> MetricItem:
    """Read classification agreement from the eval output file."""
    value, note = _read_classification_agreement()
    return MetricItem(
        name="Classification agreement (rules, synthetic)",
        formula="correct root-cause assignments / evaluated clusters",
        data_window="Eval run on synthetic data (tfidf path)",
        value=value,
        numerator=None,
        denominator=None,
        note=note,
        synthetic=True,
    )


def compute_metrics(db: Session) -> MetricsResponse:
    """Compute all five system metrics and return the response."""
    items: list[MetricItem] = [
        _classification_agreement(),
        _review_acceptance(db),
        _repeat_rate(db),
        _action_closure_rate(db),
        _time_to_identify(db),
    ]
    return MetricsResponse(metrics=items, synthetic=True)
