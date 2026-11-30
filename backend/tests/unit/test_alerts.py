from datetime import UTC, datetime, timedelta

from app.services.alerts import (
    evaluate_cluster_alerts,
    evaluate_spike_from_weekly_counts,
    iso_week_start_utc,
)
from app.services.signals import ClusterSignals, SignalComplaintInput


def test_spike_hand_checkable_and_edge_cases() -> None:
    w0 = iso_week_start_utc(datetime(2026, 1, 5, tzinfo=UTC))
    weeks = [w0 + timedelta(weeks=i) for i in range(9)]

    # 1,1,2,1,1,2,1,1 then 12 -> mean=1.25, sd~0.433, z~24.8 -> high
    alert = evaluate_spike_from_weekly_counts([1, 1, 2, 1, 1, 2, 1, 1, 12], weeks, "C1")
    assert alert is not None
    assert alert.alert_type == "spike"
    assert alert.severity == "high"
    assert alert.created_at == weeks[8] + timedelta(weeks=1)

    # Count 3 (< min 5) -> no alert
    assert evaluate_spike_from_weekly_counts([1, 1, 1, 1, 1, 1, 1, 1, 3], weeks, "C1") is None

    # All-ones baseline (SD 0 -> floor 1.0) with count 5 -> z = (5 - 1)/1 = 4.0 -> high
    alert_zero_sd = evaluate_spike_from_weekly_counts([1, 1, 1, 1, 1, 1, 1, 1, 5], weeks, "C1")
    assert alert_zero_sd is not None
    assert alert_zero_sd.severity == "high"

    # Fewer than 8 weeks of history -> no alert
    assert evaluate_spike_from_weekly_counts([1, 1, 1, 1, 1, 1, 1, 12], weeks[:8], "C1") is None


def test_repeat_surge_and_fast_close_return_boundaries() -> None:
    as_of = datetime(2026, 3, 1, 12, 0, tzinfo=UTC)
    complaints = [
        SignalComplaintInput("1", "C1", "cat", as_of - timedelta(days=5), None, 0),
        SignalComplaintInput("2", "C1", "cat", as_of - timedelta(days=4), None, 0),
        SignalComplaintInput("3", "C1", "cat", as_of - timedelta(days=3), None, 0),
        SignalComplaintInput("4", "C1", "cat", as_of - timedelta(days=2), None, 0),
        SignalComplaintInput("5", "C1", "cat", as_of - timedelta(days=1), None, 0),
    ]
    # 3/5 repeats = 0.6 (>= 0.5, < 0.7 -> medium); fast_close_return 0.4 (2/5 cases < 3)
    sig_med = ClusterSignals("C1", 0.6, 0.0, 0.4, 0.0, 0.0, 0.4, 3, 5)
    is_rep = {"1": True, "2": True, "3": True, "4": False, "5": False}
    alerts = evaluate_cluster_alerts(
        complaints, {"C1": sig_med}, is_rep, as_of=as_of, repeat_window_days=30
    )
    assert [(a.alert_type, a.severity) for a in alerts] == [("repeat_surge", "medium")]

    # High repeat_surge (4/5 = 0.8 >= 0.7) and high fast_close_return (3/5 = 0.6 >= 0.6)
    sig_high = ClusterSignals("C1", 0.8, 0.0, 0.6, 0.0, 0.0, 0.6, 4, 5)
    is_rep_high = {"1": True, "2": True, "3": True, "4": True, "5": False}
    alerts2 = evaluate_cluster_alerts(
        complaints, {"C1": sig_high}, is_rep_high, as_of=as_of, repeat_window_days=30
    )
    assert {(a.alert_type, a.severity) for a in alerts2} == {
        ("repeat_surge", "high"),
        ("fast_close_return", "high"),
    }
