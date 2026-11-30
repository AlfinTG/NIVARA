"""Pure block-wise clustering and location assignment service (no DB access)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np
from sklearn.cluster import AgglomerativeClustering

from app.models.enums import ClusterStatus, LocationLevel

MIN_CLUSTER_SIZE = 3


@dataclass(frozen=True)
class ClusterMetadata:
    """Computed metadata for one cluster of size >= MIN_CLUSTER_SIZE."""

    cluster_index: int
    department_id: Any
    category_id: Any
    member_ids: tuple[Any, ...]
    size: int
    location_level: str
    location_share: float
    district: str | None
    block: str | None
    ward: str | None
    first_seen: datetime
    last_seen: datetime
    status: str = ClusterStatus.NEW.value


@dataclass(frozen=True)
class ClusteringResult:
    """Output of pure block-wise clustering."""

    assignments: dict[Any, int]
    clusters: list[ClusterMetadata]
    block_count: int
    largest_block_size: int


def _pick_dominant(
    values: Sequence[str | None], total: int
) -> tuple[str | None, float]:
    """Return (winner, share) among non-null values with alphabetical tie-breaking."""
    counts = Counter(v for v in values if v)
    if not counts or total <= 0:
        return None, 0.0
    max_count = max(counts.values())
    winner = min(k for k, c in counts.items() if c == max_count)
    return winner, max_count / total


def assign_location(
    districts: Sequence[str | None],
    blocks: Sequence[str | None],
    wards: Sequence[str | None],
    threshold: float,
) -> tuple[str, float, str | None, str | None, str | None]:
    """Assign cluster location_level, location_share, district, block, ward.

    Follows doc 05 §2.7:
    - Ward if >= threshold of cluster complaints share one non-null ward.
    - Otherwise block under the same >= threshold rule.
    - Otherwise plurality district with its real share.
    Ties break alphabetically. Only the field at the chosen level is populated.
    """
    total = len(districts)
    ward_winner, ward_share = _pick_dominant(wards, total)
    if ward_winner is not None and ward_share >= threshold:
        return LocationLevel.WARD.value, ward_share, None, None, ward_winner

    block_winner, block_share = _pick_dominant(blocks, total)
    if block_winner is not None and block_share >= threshold:
        return LocationLevel.BLOCK.value, block_share, None, block_winner, None

    dist_winner, dist_share = _pick_dominant(districts, total)
    return LocationLevel.DISTRICT.value, dist_share, dist_winner, None, None


def cluster_complaints(
    *,
    ids: Sequence[Any],
    vectors: Sequence[np.ndarray] | np.ndarray,
    department_ids: Sequence[Any],
    category_ids: Sequence[Any],
    districts: Sequence[str | None],
    blocks: Sequence[str | None],
    wards: Sequence[str | None],
    created_ats: Sequence[datetime],
    distance_threshold: float,
    location_dominance_threshold: float,
    random_seed: int = 42,
) -> ClusteringResult:
    """Cluster complaints inside each (department_id, category_id) block.

    Pure function with no database access. Inputs are sorted deterministically
    within each block before running AgglomerativeClustering (average linkage,
    cosine metric, n_clusters=None, distance_threshold).
    """
    _ = random_seed  # Kept in signature for deterministic pipeline/eval parity
    n = len(ids)
    if n == 0:
        return ClusteringResult(
            assignments={},
            clusters=[],
            block_count=0,
            largest_block_size=0,
        )

    block_indices: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i in range(n):
        key = (str(department_ids[i]), str(category_ids[i]))
        block_indices[key].append(i)

    sorted_block_keys = sorted(block_indices.keys())
    largest_block_size = max(len(v) for v in block_indices.values())

    assignments: dict[Any, int] = {}
    clusters: list[ClusterMetadata] = []
    next_cluster_idx = 0

    for bkey in sorted_block_keys:
        idxs = sorted(
            block_indices[bkey],
            key=lambda i: (created_ats[i].isoformat(), str(ids[i])),
        )
        if len(idxs) < MIN_CLUSTER_SIZE:
            continue

        x_block = np.vstack([np.asarray(vectors[i], dtype=np.float32) for i in idxs])
        model = AgglomerativeClustering(
            n_clusters=None,
            metric="cosine",
            linkage="average",
            distance_threshold=distance_threshold,
        )
        labels = model.fit_predict(x_block)

        grouped: dict[int, list[int]] = defaultdict(list)
        for pos, label in enumerate(labels):
            grouped[int(label)].append(idxs[pos])

        # Sort groups deterministically by their first member's sort key
        valid_groups = [
            members for members in grouped.values() if len(members) >= MIN_CLUSTER_SIZE
        ]
        valid_groups.sort(
            key=lambda m: (created_ats[m[0]].isoformat(), str(ids[m[0]]))
        )

        for members in valid_groups:
            c_idx = next_cluster_idx
            next_cluster_idx += 1

            member_ids = tuple(ids[i] for i in members)
            for mid in member_ids:
                assignments[mid] = c_idx

            loc_level, loc_share, dist, blk, wrd = assign_location(
                [districts[i] for i in members],
                [blocks[i] for i in members],
                [wards[i] for i in members],
                location_dominance_threshold,
            )
            member_times = [created_ats[i] for i in members]
            clusters.append(
                ClusterMetadata(
                    cluster_index=c_idx,
                    department_id=department_ids[members[0]],
                    category_id=category_ids[members[0]],
                    member_ids=member_ids,
                    size=len(members),
                    location_level=loc_level,
                    location_share=loc_share,
                    district=dist,
                    block=blk,
                    ward=wrd,
                    first_seen=min(member_times),
                    last_seen=max(member_times),
                    status=ClusterStatus.NEW.value,
                )
            )

    return ClusteringResult(
        assignments=assignments,
        clusters=clusters,
        block_count=len(sorted_block_keys),
        largest_block_size=largest_block_size,
    )
