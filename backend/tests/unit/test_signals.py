from datetime import UTC, datetime, timedelta

from app.services.signals import SignalComplaintInput, compute_signals


def _dt(day: int, month: int = 1) -> datetime:
    return datetime(2026, month, day, 12, 0, tzinfo=UTC)


def test_hand_checkable_signals_fixture() -> None:
    # Category median close = 8 days, standard = 7 days
    complaints = [
        SignalComplaintInput("A", "C1", "cat1", _dt(1, 1), _dt(2, 1), 0),
        SignalComplaintInput("B", "C1", "cat1", _dt(10, 1), _dt(20, 1), 1),
        SignalComplaintInput("C", "C1", "cat1", _dt(25, 1), _dt(26, 1), 0),
        SignalComplaintInput("D", "C1", "cat1", _dt(1, 3), None, 0),
        SignalComplaintInput("E", "C1", "cat1", _dt(5, 3), _dt(12, 3), 0),
        SignalComplaintInput("U", None, "cat1", _dt(2, 1), _dt(3, 1), 0),
    ]
    res = compute_signals(
        complaints,
        repeat_window_days=30,
        service_standards_days={"cat1": 7},
        category_medians_days={"cat1": 8.0},
        category_closed_counts={"cat1": 10},
    )

    assert res.is_repeat_by_id == {
        "A": False,
        "B": True,
        "C": True,
        "D": False,
        "E": False,
        "U": False,
    }
    sig = res.cluster_signals["C1"]
    assert sig.repeat_rate == 0.4
    assert sig.reopen_rate == 0.2
    assert sig.fast_close_return_rate == 0.25
    assert sig.sla_gap_days == -3.0
    assert sig.share_over_standard == 0.25
    assert sig.fast_close_share == 0.5


def test_repeat_boundary_30_vs_31_days() -> None:
    base_close = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    complaints = [
        SignalComplaintInput("A", "C1", "cat1", base_close - timedelta(days=1), base_close, 0),
        SignalComplaintInput("B30", "C1", "cat1", base_close + timedelta(days=30), None, 0),
        SignalComplaintInput("C31", "C1", "cat1", base_close + timedelta(days=31), None, 0),
    ]
    res = compute_signals(
        complaints,
        repeat_window_days=30,
        service_standards_days={"cat1": 5},
    )
    assert res.is_repeat_by_id["B30"] is True
    assert res.is_repeat_by_id["C31"] is False
    # Fewer than 5 closed complaints -> fast-close signals are 0
    assert res.cluster_signals["C1"].fast_close_return_rate == 0.0
    assert res.cluster_signals["C1"].fast_close_share == 0.0
