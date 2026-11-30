"""Pure intervention before/after repeat-rate measurement helpers (Phase 5)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.services.signals import SignalComplaintInput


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
