from datetime import UTC, datetime, timedelta

import numpy as np

from app.services.clustering import assign_location, cluster_complaints


def _dt(hours: int) -> datetime:
    return datetime(2026, 1, 1, 0, 0, tzinfo=UTC) + timedelta(hours=hours)


def test_block_wise_isolation_and_min_size() -> None:
    # Two different blocks with identical vectors must never merge;
    # group of 2 in block B is discarded; group of 3 in block A is kept.
    ids = ["a1", "a2", "a3", "b1", "b2"]
    vecs = np.array(
        [
            [1.0, 0.0],
            [1.0, 0.0],
            [1.0, 0.0],
            [1.0, 0.0],
            [1.0, 0.0],
        ],
        dtype=np.float32,
    )
    res = cluster_complaints(
        ids=ids,
        vectors=vecs,
        department_ids=["D1", "D1", "D1", "D2", "D2"],
        category_ids=["C1", "C1", "C1", "C1", "C1"],
        districts=["Bhopal"] * 5,
        blocks=["B1"] * 5,
        wards=["W1"] * 5,
        created_ats=[_dt(1), _dt(5), _dt(2), _dt(3), _dt(4)],
        distance_threshold=0.3,
        location_dominance_threshold=0.6,
    )
    assert res.block_count == 2
    assert res.largest_block_size == 3
    assert len(res.clusters) == 1
    assert set(res.assignments.keys()) == {"a1", "a2", "a3"}
    assert "b1" not in res.assignments
    assert "b2" not in res.assignments
    assert res.clusters[0].first_seen == _dt(1)
    assert res.clusters[0].last_seen == _dt(5)


def test_deterministic_partition_regardless_of_input_order() -> None:
    vecs = np.array(
        [
            [1.0, 0.0],
            [0.99, 0.1],
            [0.98, 0.12],
            [0.0, 1.0],
            [0.1, 0.99],
            [0.12, 0.98],
        ],
        dtype=np.float32,
    )
    ids = ["c1", "c2", "c3", "c4", "c5", "c6"]
    times = [_dt(i) for i in range(6)]

    res1 = cluster_complaints(
        ids=ids,
        vectors=vecs,
        department_ids=["D1"] * 6,
        category_ids=["C1"] * 6,
        districts=["Bhopal"] * 6,
        blocks=["B1"] * 6,
        wards=["W1"] * 6,
        created_ats=times,
        distance_threshold=0.2,
        location_dominance_threshold=0.6,
    )

    rev = list(reversed(range(6)))
    res2 = cluster_complaints(
        ids=[ids[i] for i in rev],
        vectors=vecs[rev],
        department_ids=["D1"] * 6,
        category_ids=["C1"] * 6,
        districts=["Bhopal"] * 6,
        blocks=["B1"] * 6,
        wards=["W1"] * 6,
        created_ats=[times[i] for i in rev],
        distance_threshold=0.2,
        location_dominance_threshold=0.6,
    )

    part1 = {frozenset(c.member_ids) for c in res1.clusters}
    part2 = {frozenset(c.member_ids) for c in res2.clusters}
    assert part1 == part2 == {frozenset({"c1", "c2", "c3"}), frozenset({"c4", "c5", "c6"})}


def test_location_assignment_thresholds_nulls_and_ties() -> None:
    # Exact threshold 0.6 (3/5) at ward level -> ward
    lvl, share, dist, blk, wrd = assign_location(
        ["Bhopal"] * 5,
        ["B1"] * 5,
        ["W2", "W2", "W2", "W1", None],
        0.6,
    )
    assert (lvl, share, dist, blk, wrd) == ("ward", 0.6, None, None, "W2")

    # Just below threshold (2/5 = 0.4) at ward, but 3/5 at block -> block
    lvl, share, dist, blk, wrd = assign_location(
        ["Bhopal"] * 5,
        ["B2", "B2", "B2", "B1", "B1"],
        ["W1", "W1", None, None, None],
        0.6,
    )
    assert (lvl, share, dist, blk, wrd) == ("block", 0.6, None, "B2", None)

    # Below threshold at ward & block -> plurality district with real share, alpha tie-break
    lvl, share, dist, blk, wrd = assign_location(
        ["Indore", "Bhopal", "Indore", "Bhopal", "Ujjain"],
        ["B1", "B2", "B3", "B4", "B5"],
        [None] * 5,
        0.6,
    )
    assert (lvl, share, dist, blk, wrd) == ("district", 0.4, "Bhopal", None, None)
