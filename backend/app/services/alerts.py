"""Pure alert rules service (doc 05 §2.8a). No DB access, no datetime.now()."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

from app.models.enums import AlertSeverity, AlertType
from app.services.signals import ClusterSignals, SignalComplaintInput

SPIKE_BASELINE_WEEKS = 8
SPIKE_MIN_COUNT = 5
SPIKE_Z_LOW = 2.0
SPIKE_Z_MEDIUM = 3.0
SPIKE_Z_HIGH = 4.0
SPIKE_SD_FLOOR = 1.0

REPEAT_SURGE_MIN_COUNT = 3
REPEAT_SURGE_SHARE_MEDIUM = 0.5
REPEAT_SURGE_SHARE_HIGH = 0.7

FAST_CLOSE_RETURN_MIN_COUNT = 3
FAST_CLOSE_RETURN_RATE_MEDIUM = 0.4
FAST_CLOSE_RETURN_RATE_HIGH = 0.6


@dataclass(frozen=True)
class AlertCandidate:
    """Alert generated for a cluster."""

    cluster_id: Any
    alert_type: str
    severity: str
    created_at: datetime


def iso_week_start_utc(dt: datetime) -> datetime:
    """Return Monday 00:00:00 UTC of the ISO week containing dt."""
    utc_dt = dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    monday = utc_dt.date() - timedelta(days=utc_dt.weekday())
    return datetime(monday.year, monday.month, monday.day, tzinfo=UTC)


def evaluate_spike_from_weekly_counts(
    weekly_counts: Sequence[int],
    week_starts: Sequence[datetime],
    cluster_id: Any,
) -> AlertCandidate | None:
    """Replay weekly counts to find the first triggering spike week."""
    if len(weekly_counts) <= SPIKE_BASELINE_WEEKS:
        return None

    for idx in range(SPIKE_BASELINE_WEEKS, len(weekly_counts)):
        count = weekly_counts[idx]
        if count < SPIKE_MIN_COUNT:
            continue
        baseline = np.array(
            weekly_counts[idx - SPIKE_BASELINE_WEEKS : idx], dtype=np.float64
        )
        mean = float(np.mean(baseline))
        sd = float(np.std(baseline, ddof=0))
        effective_sd = sd if sd > 0.0 else SPIKE_SD_FLOOR
        if sd > 0.0 and count <= mean + 2.0 * sd:
            continue
        z = (count - mean) / effective_sd
        if z <= SPIKE_Z_LOW:
            continue

        if z >= SPIKE_Z_HIGH:
            severity = AlertSeverity.HIGH.value
        elif z >= SPIKE_Z_MEDIUM:
            severity = AlertSeverity.MEDIUM.value
        else:
            severity = AlertSeverity.LOW.value

        return AlertCandidate(
            cluster_id=cluster_id,
            alert_type=AlertType.SPIKE.value,
            severity=severity,
            created_at=week_starts[idx] + timedelta(weeks=1),
        )

    return None


def evaluate_cluster_alerts(
    complaints: Sequence[SignalComplaintInput],
    cluster_signals: dict[Any, ClusterSignals],
    is_repeat_by_id: dict[Any, bool],
    *,
    as_of: datetime | None,
    repeat_window_days: int,
) -> list[AlertCandidate]:
    """Evaluate spike (historical replay), repeat_surge, and fast_close_return alerts."""
    if as_of is None or not cluster_signals:
        return []

    by_cluster: dict[Any, list[SignalComplaintInput]] = defaultdict(list)
    for c in complaints:
        if c.cluster_id is not None:
            by_cluster[c.cluster_id].append(c)

    alerts: list[AlertCandidate] = []
    window_start = as_of - timedelta(days=repeat_window_days)

    for cid, sig in cluster_signals.items():
        members = by_cluster.get(cid, [])
        if not members:
            continue

        # 1. Spike (replay over ISO weeks, zero-filled)
        counts_by_week: dict[datetime, int] = defaultdict(int)
        for m in members:
            counts_by_week[iso_week_start_utc(m.created_at)] += 1

        first_week = min(counts_by_week.keys())
        last_week = max(counts_by_week.keys())
        week_starts: list[datetime] = []
        weekly_counts: list[int] = []
        cur = first_week
        while cur <= last_week:
            week_starts.append(cur)
            weekly_counts.append(counts_by_week.get(cur, 0))
            cur += timedelta(weeks=1)

        spike_alert = evaluate_spike_from_weekly_counts(weekly_counts, week_starts, cid)
        if spike_alert is not None:
            alerts.append(spike_alert)

        # 2. Repeat surge as of as_of in (as_of - N days, as_of]
        recent_members = [
            m for m in members if window_start < m.created_at <= as_of
        ]
        recent_repeats = sum(
            1 for m in recent_members if is_repeat_by_id.get(m.id, False)
        )
        if recent_members and recent_repeats >= REPEAT_SURGE_MIN_COUNT:
            repeat_share = recent_repeats / len(recent_members)
            if repeat_share >= REPEAT_SURGE_SHARE_MEDIUM:
                sev = (
                    AlertSeverity.HIGH.value
                    if repeat_share >= REPEAT_SURGE_SHARE_HIGH
                    else AlertSeverity.MEDIUM.value
                )
                alerts.append(
                    AlertCandidate(
                        cluster_id=cid,
                        alert_type=AlertType.REPEAT_SURGE.value,
                        severity=sev,
                        created_at=as_of,
                    )
                )

        # 3. Fast-close-return at cluster level
        fcr_cases = round(sig.fast_close_return_rate * sig.closed_count)
        if (
            fcr_cases >= FAST_CLOSE_RETURN_MIN_COUNT
            and sig.fast_close_return_rate >= FAST_CLOSE_RETURN_RATE_MEDIUM
        ):
            sev = (
                AlertSeverity.HIGH.value
                if sig.fast_close_return_rate >= FAST_CLOSE_RETURN_RATE_HIGH
                else AlertSeverity.MEDIUM.value
            )
            alerts.append(
                AlertCandidate(
                    cluster_id=cid,
                    alert_type=AlertType.FAST_CLOSE_RETURN.value,
                    severity=sev,
                    created_at=as_of,
                )
            )

    return alerts
