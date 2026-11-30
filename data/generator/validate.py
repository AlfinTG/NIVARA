# ruff: noqa: E402
"""Validation checks for Nivara synthetic data (doc 13 section 10)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from data.generator.generate import GT_COLUMNS, MAIN_COLUMNS, generate_dataset

# Independent regexes for fake PII verification
PHONE_RE = re.compile(r"(?:\+91-)?(?:99900|98000)[-\s]?\d{5}|[९८][०-९]{9}")
ID_RE = re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")
EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@example\.(?:com|org)\b")
NAME_RE = re.compile(r"(?:my name is \w+|mera naam \w+ hai|मेरा नाम \S+ है)")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def detect_pii_types(text: str) -> list[str]:
    found = []
    if EMAIL_RE.search(text):
        found.append("email")
    if ID_RE.search(text):
        found.append("id")
    if NAME_RE.search(text):
        found.append("name")
    if PHONE_RE.search(text):
        found.append("phone")
    return sorted(found)


def _detect_language(text: str) -> str:
    if DEVANAGARI_RE.search(text):
        return "hi"
    hinglish_markers = ("mein", "nahi", "paani", "kachra", "naali", "ka ", "ki ", "ke ", "hai")
    lower = f" {text.lower()} "
    if any(f" {m}" in lower for m in hinglish_markers):
        return "mixed"
    return "en"


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_outputs(out_dir: Path) -> list[str]:
    """Run all doc 13 §10 checks and return list of error strings (empty if passed)."""
    errors: list[str] = []

    main_path = out_dir / "nivara_synthetic_v1.csv"
    gt_path = out_dir / "ground_truth.csv"
    meta_path = out_dir / "ground_truth_meta.json"
    splits_path = out_dir / "splits.csv"
    ref_path = out_dir / "reference_data.json"

    for p in [main_path, gt_path, meta_path, splits_path, ref_path]:
        if not p.exists():
            return [f"Missing required output file: {p}"]

    meta = json.loads(meta_path.read_text(encoding="utf-8"))

    with main_path.open("r", encoding="utf-8") as f:
        main_reader = csv.DictReader(f)
        if main_reader.fieldnames != MAIN_COLUMNS:
            errors.append(f"Main CSV columns mismatch: {main_reader.fieldnames}")
        main_rows = list(main_reader)

    with gt_path.open("r", encoding="utf-8") as f:
        gt_reader = csv.DictReader(f)
        if gt_reader.fieldnames != GT_COLUMNS:
            errors.append(f"Ground truth CSV columns mismatch: {gt_reader.fieldnames}")
        gt_rows = list(gt_reader)

    if len(main_rows) != meta["total_rows"] or len(main_rows) != len(gt_rows):
        errors.append(
            f"Row count mismatch: main={len(main_rows)}, "
            f"gt={len(gt_rows)}, meta={meta['total_rows']}"
        )

    gt_by_ref = {g["complaint_ref"]: g for g in gt_rows}

    # Check types, timestamps, status consistency, and fake PII tagging
    pii_tagged_count = 0
    lang_counts = Counter()

    for row in main_rows:
        ref_id = row["complaint_ref"]
        if not ref_id or not row["department"] or not row["category"] or not row["text"]:
            errors.append(f"Missing required field on row {ref_id}")
            break

        try:
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"Invalid created_at on {ref_id}: {row['created_at']}")
            continue

        closed = None
        if row["closed_at"]:
            try:
                closed = datetime.fromisoformat(row["closed_at"].replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"Invalid closed_at on {ref_id}: {row['closed_at']}")
                continue
            if closed < created:
                errors.append(f"closed_at < created_at on {ref_id}")

        try:
            reopen_count = int(row["reopen_count"])
            if reopen_count < 0:
                errors.append(f"Negative reopen_count on {ref_id}")
        except ValueError:
            errors.append(f"Invalid reopen_count on {ref_id}")
            continue

        status = row["status"]
        if status not in ("open", "closed", "reopened"):
            errors.append(f"Invalid status on {ref_id}: {status}")
        elif status == "open" and (closed is not None or reopen_count != 0):
            errors.append(f"Inconsistent open status on {ref_id}")
        elif status == "closed" and closed is None:
            errors.append(f"Closed status missing closed_at on {ref_id}")
        elif status == "reopened" and reopen_count < 1:
            errors.append(f"Reopened status has reopen_count < 1 on {ref_id}")

        if row["citizen_feedback"]:
            fb = int(row["citizen_feedback"])
            if fb < 1 or fb > 5:
                errors.append(f"Invalid citizen_feedback on {ref_id}: {fb}")

        # Language mix tally
        lang_counts[_detect_language(row["text"])] += 1

        # Fake PII check
        gt = gt_by_ref.get(ref_id)
        if not gt:
            errors.append(f"Missing ground truth row for {ref_id}")
            continue
        expected_tags = ";".join(detect_pii_types(row["text"]))
        if expected_tags != gt["fake_pii_types"]:
            errors.append(
                f"PII tag mismatch on {ref_id}: "
                f"expected={expected_tags!r}, got={gt['fake_pii_types']!r}"
            )
        if gt["fake_pii_types"]:
            pii_tagged_count += 1

    # Language mix within 3 points of targets (45% hi, 35% en, 20% mixed)
    total = len(main_rows)
    if total > 0:
        hi_pct = 100.0 * lang_counts["hi"] / total
        en_pct = 100.0 * lang_counts["en"] / total
        mix_pct = 100.0 * lang_counts["mixed"] / total
        if abs(hi_pct - 45.0) > 3.0 or abs(en_pct - 35.0) > 3.0 or abs(mix_pct - 20.0) > 3.0:
            errors.append(
                f"Language mix out of 3pt tolerance: "
                f"hi={hi_pct:.1f}%, en={en_pct:.1f}%, mixed={mix_pct:.1f}%"
            )

        pii_pct = 100.0 * pii_tagged_count / total
        if abs(pii_pct - 8.0) > 2.0:
            errors.append(f"Fake PII rate out of tolerance (target ~8%): {pii_pct:.2f}%")

    # No P6 in ground truth
    p6_rows = [
        g for g in gt_rows
        if "P6" in g["true_cluster_id"] or g["true_root_cause"] == "HANDOFF_LOOP"
    ]
    if p6_rows:
        errors.append(f"Found {len(p6_rows)} P6/HANDOFF_LOOP rows in ground truth")

    # E1 check: P1 repeat rate measurably lower after D than before D
    d_dt = datetime.fromisoformat(meta["e1_date_d"].replace("Z", "+00:00"))
    p1_before = []
    p1_after = []
    for row in main_rows:
        gt = gt_by_ref[row["complaint_ref"]]
        if gt["true_cluster_id"] == "CLUSTER_P1":
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
            is_rep = gt["is_planted_repeat"] == "true"
            if created <= d_dt:
                p1_before.append(is_rep)
            else:
                p1_after.append(is_rep)

    if not p1_before or not p1_after:
        errors.append("Missing P1 rows before or after E1 date D")
    else:
        rate_before = sum(p1_before) / len(p1_before)
        rate_after = sum(p1_after) / len(p1_after)
        if rate_after >= rate_before:
            errors.append(
                f"E1 check failed: P1 repeat rate after D ({rate_after:.2f}) "
                f">= before D ({rate_before:.2f})"
            )

    # P8 spike check (>= 5x baseline weekly volume)
    spike_start = datetime.fromisoformat(meta["p8_spike_start"].replace("Z", "+00:00"))
    spike_end = datetime.fromisoformat(meta["p8_spike_end"].replace("Z", "+00:00"))
    p8_base_count = 0
    p8_spike_count = 0
    for row in main_rows:
        gt = gt_by_ref[row["complaint_ref"]]
        if gt["true_cluster_id"] == "CLUSTER_P8":
            created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
            if spike_start <= created <= spike_end:
                p8_spike_count += 1
            else:
                p8_base_count += 1
    base_weekly = p8_base_count / 32.0
    spike_weekly = p8_spike_count / 2.0
    if base_weekly <= 0 or spike_weekly < 5.0 * base_weekly:
        errors.append(
            f"P8 spike check failed: spike_weekly={spike_weekly:.2f}, base_weekly={base_weekly:.2f}"
        )

    # Determinism check: regenerating small sample with same seed gives identical bytes
    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        generate_dataset(seed=meta["seed"], n=200, out_dir=tmp1)
        generate_dataset(seed=meta["seed"], n=200, out_dir=tmp2)
        h1 = _file_sha256(Path(tmp1) / "nivara_synthetic_v1.csv")
        h2 = _file_sha256(Path(tmp2) / "nivara_synthetic_v1.csv")
        if h1 != h2:
            errors.append(f"Determinism check failed: {h1} != {h2}")

    return errors


def print_sample_30(out_dir: Path, seed: int = 42) -> None:
    main_path = out_dir / "nivara_synthetic_v1.csv"
    with main_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rng = random.Random(seed)
    sample = rng.sample(rows, k=min(30, len(rows)))
    for idx, row in enumerate(sample, 1):
        print(
            f"{idx:02d}. [{row['complaint_ref']}] ({row['department']} / {row['category']}) "
            f"[{row['ward']}, {row['status']}] {row['text']}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate Nivara synthetic dataset")
    parser.add_argument("--dir", type=str, default="data/output", help="Output directory")
    parser.add_argument(
        "--sample-30", action="store_true", help="Print 30 random rows for manual inspection"
    )
    args = parser.parse_args()
    out_dir = Path(args.dir)

    if args.sample_30:
        print_sample_30(out_dir)
        return

    errors = validate_outputs(out_dir)
    if errors:
        print("VALIDATION FAILED:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    meta = json.loads((out_dir / "ground_truth_meta.json").read_text(encoding="utf-8"))
    print("VALIDATION PASSED")
    print(f"  Total rows: {meta['total_rows']}")
    print(f"  Pattern counts: {meta['pattern_counts']}")
    print(f"  Language counts: {meta['language_counts']}")
    print(f"  Fake PII count: {meta['fake_pii_count']}")


if __name__ == "__main__":
    main()
