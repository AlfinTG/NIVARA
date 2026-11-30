"""Pure signal computation service (no database access, no datetime.now())."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median
from typing import Any

FAST_CLOSE_RATIO = 0.25
MIN_CATEGORY_CLOSED_FOR_FAST_CLOSE = 5


@dataclass(frozen=True)
class SignalComplaintInput:
    """Plain input record for signal computation."""

    id: Any
    cluster_id: Any | None
    category_id: Any
    created_at: datetime
    closed_at: datetime | None
    reopen_count: int


@dataclass(frozen=True)
class ClusterSignals:
    """Computed recurrence and resolution-quality signals for one cluster."""

    cluster_id: Any
    repeat_rate: float
    reopen_rate: float
    fast_close_return_rate: float
    sla_gap_days: float
    share_over_standard: float
    fast_close_share: float
    repeat_count: int
    closed_count: int


@dataclass(frozen=True)
class SignalsResult:
    """Signals output across all complaints and clusters in scope."""

    as_of: datetime | None
    is_repeat_by_id: dict[Any, bool]
    cluster_signals: dict[Any, ClusterSignals]
    category_medians_days: dict[Any, float]


def _close_days(created_at: datetime, closed_at: datetime) -> float:
    return (closed_at - created_at).total_seconds() / 86400.0


def compute_category_medians(
    complaints: Sequence[SignalComplaintInput],
) -> dict[Any, float]:
    """Compute median close days per category over closed complaints in scope."""
    by_cat: dict[Any, list[float]] = defaultdict(list)
    for c in complaints:
        if c.closed_at is not None:
            by_cat[c.category_id].append(_close_days(c.created_at, c.closed_at))
    return {cat_id: float(median(days)) for cat_id, days in by_cat.items() if days}


def compute_category_closed_counts(
    complaints: Sequence[SignalComplaintInput],
) -> dict[Any, int]:
    """Count closed complaints per category in scope."""
    counts: dict[Any, int] = defaultdict(int)
    for c in complaints:
        if c.closed_at is not None:
            counts[c.category_id] += 1
    return dict(counts)


def compute_signals(
    complaints: Sequence[SignalComplaintInput],
    *,
    repeat_window_days: int,
    service_standards_days: dict[Any, int],
    category_medians_days: dict[Any, float] | None = None,
    category_closed_counts: dict[Any, int] | None = None,
) -> SignalsResult:
    """Compute repeat flags and cluster signals purely from complaint data."""
    if not complaints:
        return SignalsResult(
            as_of=None,
            is_repeat_by_id={},
            cluster_signals={},
            category_medians_days={},
        )

    as_of = max(c.created_at for c in complaints)
    medians = (
        category_medians_days
        if category_medians_days is not None
        else compute_category_medians(complaints)
    )
    cat_closed_counts = (
        category_closed_counts
        if category_closed_counts is not None
        else compute_category_closed_counts(complaints)
    )

    window = timedelta(days=repeat_window_days)
    is_repeat_by_id: dict[Any, bool] = {c.id: False for c in complaints}
    by_cluster: dict[Any, list[SignalComplaintInput]] = defaultdict(list)
    for c in complaints:
        if c.cluster_id is not None:
            by_cluster[c.cluster_id].append(c)

    cluster_signals: dict[Any, ClusterSignals] = {}
    for cid, members in by_cluster.items():
        size = len(members)
        sorted_members = sorted(members, key=lambda m: (m.created_at, str(m.id)))
        closed_members = [m for m in sorted_members if m.closed_at is not None]

        # Repeat: another complaint in C closed at or before X.created_at within N days
        repeat_count = 0
        for x in sorted_members:
            is_rep = any(
                other.id != x.id
                and other.closed_at is not None
                and other.closed_at <= x.created_at
                and (x.created_at - other.closed_at) <= window
                for other in closed_members
            )
            is_repeat_by_id[x.id] = is_rep
            if is_rep:
                repeat_count += 1

        reopen_count = sum(1 for m in members if m.reopen_count >= 1)

        cat_id = members[0].category_id
        cat_median = medians.get(cat_id)
        cat_closed_n = cat_closed_counts.get(cat_id, 0)
        fast_close_eligible = (
            cat_median is not None
            and cat_closed_n >= MIN_CATEGORY_CLOSED_FOR_FAST_CLOSE
        )
        fast_threshold_days = (FAST_CLOSE_RATIO * cat_median) if fast_close_eligible else 0.0

        fast_closed_members = [
            m
            for m in closed_members
            if fast_close_eligible
            and m.closed_at is not None
            and _close_days(m.created_at, m.closed_at) < fast_threshold_days
        ]

        fast_close_return_cases = 0
        for fc in fast_closed_members:
            assert fc.closed_at is not None
            has_return = any(
                other.id != fc.id
                and fc.closed_at <= other.created_at
                and (other.created_at - fc.closed_at) <= window
                for other in sorted_members
            )
            if has_return:
                fast_close_return_cases += 1

        closed_n = len(closed_members)
        if closed_n > 0:
            close_days_list = [
                _close_days(m.created_at, m.closed_at)
                for m in closed_members
                if m.closed_at is not None
            ]
            cluster_median_close = float(median(close_days_list))
            std_days = service_standards_days.get(cat_id)
            sla_gap_days = (
                cluster_median_close - float(std_days) if std_days is not None else 0.0
            )
            share_over_standard = (
                sum(1 for d in close_days_list if d > float(std_days)) / closed_n
                if std_days is not None
                else 0.0
            )
            fast_close_share = len(fast_closed_members) / closed_n
            fast_close_return_rate = fast_close_return_cases / closed_n
        else:
            sla_gap_days = 0.0
            share_over_standard = 0.0
            fast_close_share = 0.0
            fast_close_return_rate = 0.0

        cluster_signals[cid] = ClusterSignals(
            cluster_id=cid,
            repeat_rate=repeat_count / size,
            reopen_rate=reopen_count / size,
            fast_close_return_rate=fast_close_return_rate,
            sla_gap_days=sla_gap_days,
            share_over_standard=share_over_standard,
            fast_close_share=fast_close_share,
            repeat_count=repeat_count,
            closed_count=closed_n,
        )

    return SignalsResult(
        as_of=as_of,
        is_repeat_by_id=is_repeat_by_id,
        cluster_signals=cluster_signals,
        category_medians_days=medians,
    )
