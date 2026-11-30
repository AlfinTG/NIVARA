# ruff: noqa: E402
"""CLI entry point for generating Nivara synthetic datasets and splits."""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

# Allow running directly as a script
repo_root = Path(__file__).resolve().parent.parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from data.generator.patterns import DEFAULT_END_DATE, generate_all_rows
from data.generator.reference import write_reference_data

MAIN_COLUMNS = [
    "complaint_ref",
    "department",
    "category",
    "text",
    "district",
    "block",
    "ward",
    "created_at",
    "closed_at",
    "status",
    "reopen_count",
    "citizen_feedback",
]

GT_COLUMNS = [
    "complaint_ref",
    "true_cluster_id",
    "true_root_cause",
    "true_category",
    "is_planted_repeat",
    "fake_pii_types",
]


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _build_stratified_splits(
    seed: int, gt_rows: list[dict]
) -> list[dict[str, str]]:
    """Create 70% train / 30% test split stratified by true_category."""
    rng = random.Random(seed + 101)
    by_cat: dict[str, list[str]] = defaultdict(list)
    for row in gt_rows:
        by_cat[row["true_category"]].append(row["complaint_ref"])

    split_map: dict[str, str] = {}
    for cat in sorted(by_cat.keys()):
        refs = list(by_cat[cat])
        rng.shuffle(refs)
        n_train = round(len(refs) * 0.70)
        for idx, ref_id in enumerate(refs):
            split_map[ref_id] = "train" if idx < n_train else "test"

    return [
        {"complaint_ref": r["complaint_ref"], "split": split_map[r["complaint_ref"]]}
        for r in gt_rows
    ]


def _build_tiny_upload_sample(
    seed: int, main_rows: list[dict], gt_rows: list[dict]
) -> list[dict]:
    """Build ~100-row valid CSV including >= 1 P1 chain (>= 3 rows) and fake PII rows."""
    rng = random.Random(seed + 202)
    gt_by_ref = {g["complaint_ref"]: g for g in gt_rows}

    p1_chain = [
        r for r in main_rows
        if gt_by_ref[r["complaint_ref"]]["true_cluster_id"] == "CLUSTER_P1"
        and gt_by_ref[r["complaint_ref"]]["is_planted_repeat"] == "true"
    ][:6]
    pii_rows = [
        r for r in main_rows
        if gt_by_ref[r["complaint_ref"]]["fake_pii_types"] != ""
    ][:8]

    selected_refs = {r["complaint_ref"] for r in p1_chain + pii_rows}
    remaining = [r for r in main_rows if r["complaint_ref"] not in selected_refs]
    extra = rng.sample(remaining, k=min(100 - len(selected_refs), len(remaining)))

    sample = p1_chain + pii_rows + extra
    sample.sort(key=lambda r: (r["created_at"], r["complaint_ref"]))
    return sample


def _build_fixture_50(
    main_rows: list[dict], gt_rows: list[dict]
) -> list[dict]:
    """Deterministic ~50-row sample covering all generated patterns, 3 languages,
    open/closed/reopened statuses, and >= 2 fake PII rows.
    """
    gt_by_ref = {g["complaint_ref"]: g for g in gt_rows}
    selected: list[dict] = []
    seen_refs: set[str] = set()

    def pick_one(predicate) -> None:
        for r in main_rows:
            if r["complaint_ref"] not in seen_refs and predicate(r, gt_by_ref[r["complaint_ref"]]):
                selected.append(r)
                seen_refs.add(r["complaint_ref"])
                return

    # Cover every generated pattern/cluster + P9 + background
    for cid in [
        "CLUSTER_P1",
        "CLUSTER_P2",
        "CLUSTER_P3",
        "CLUSTER_P4",
        "CLUSTER_P5",
        "CLUSTER_P7",
        "CLUSTER_P8",
    ]:
        for _ in range(3):
            pick_one(lambda _r, g, target=cid: g["true_cluster_id"] == target)

    # P9 (OTHER_UNCLEAR with empty cluster id)
    for _ in range(3):
        pick_one(lambda _r, g: g["true_root_cause"] == "OTHER_UNCLEAR")

    # Background rows across statuses
    for st in ["open", "closed", "reopened"]:
        for _ in range(3):
            pick_one(lambda r, g, s=st: g["true_cluster_id"] == "" and r["status"] == s)

    # Ensure >= 2 fake PII rows
    for _ in range(4):
        pick_one(lambda _r, g: g["fake_pii_types"] != "")

    # Fill up to 50 deterministically
    for r in main_rows:
        if len(selected) >= 50:
            break
        if r["complaint_ref"] not in seen_refs:
            selected.append(r)
            seen_refs.add(r["complaint_ref"])

    selected.sort(key=lambda r: (r["created_at"], r["complaint_ref"]))
    return selected


def generate_dataset(seed: int = 42, n: int = 8000, out_dir: Path | str = "data/output") -> None:
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    write_reference_data(out_path)
    main_rows, gt_rows, meta = generate_all_rows(seed=seed, n_total=n, end_date=DEFAULT_END_DATE)
    splits = _build_stratified_splits(seed=seed, gt_rows=gt_rows)
    tiny_sample = _build_tiny_upload_sample(seed=seed, main_rows=main_rows, gt_rows=gt_rows)
    fixture_50 = _build_fixture_50(main_rows=main_rows, gt_rows=gt_rows)

    _write_csv(out_path / "nivara_synthetic_v1.csv", MAIN_COLUMNS, main_rows)
    _write_csv(out_path / "ground_truth.csv", GT_COLUMNS, gt_rows)
    _write_csv(out_path / "splits.csv", ["complaint_ref", "split"], splits)
    _write_csv(out_path / "tiny_upload_sample.csv", MAIN_COLUMNS, tiny_sample)
    _write_csv(out_path / "fixture_50.csv", MAIN_COLUMNS, fixture_50)

    meta_path = out_path / "ground_truth_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Nivara synthetic dataset")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--n", type=int, default=8000, help="Number of complaints (default: 8000)")
    parser.add_argument(
        "--out", type=str, default="data/output", help="Output directory (default: data/output)"
    )
    args = parser.parse_args()
    generate_dataset(seed=args.seed, n=args.n, out_dir=args.out)


if __name__ == "__main__":
    main()
