"""Tests for the Nivara synthetic data generator and validator."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from data.generator.generate import MAIN_COLUMNS, generate_dataset
from data.generator.validate import validate_outputs

# Independent regexes for fake PII verification
INDEP_PHONE_RE = re.compile(r"(?:\+91-)?(?:99900|98000)[-\s]?\d{5}|[९८][०-९]{9}")
INDEP_ID_RE = re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")
INDEP_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@example\.(?:com|org)\b")
INDEP_NAME_RE = re.compile(r"(?:my name is \w+|mera naam \w+ hai|मेरा नाम \S+ है)")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_seed_determinism_and_uniqueness(tmp_path: Path) -> None:
    d1 = tmp_path / "run1"
    d2 = tmp_path / "run2"
    d3 = tmp_path / "run3"

    generate_dataset(seed=42, n=250, out_dir=d1)
    generate_dataset(seed=42, n=250, out_dir=d2)
    generate_dataset(seed=99, n=250, out_dir=d3)

    assert _sha256(d1 / "nivara_synthetic_v1.csv") == _sha256(d2 / "nivara_synthetic_v1.csv")
    assert _sha256(d1 / "ground_truth.csv") == _sha256(d2 / "ground_truth.csv")
    assert _sha256(d1 / "nivara_synthetic_v1.csv") != _sha256(d3 / "nivara_synthetic_v1.csv")


def test_main_csv_columns_and_no_ground_truth(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=200, out_dir=tmp_path)
    with (tmp_path / "nivara_synthetic_v1.csv").open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == MAIN_COLUMNS
        forbidden = {
            "true_cluster_id",
            "true_root_cause",
            "true_category",
            "is_planted_repeat",
            "fake_pii_types",
        }
        assert forbidden.isdisjoint(set(reader.fieldnames or []))


def test_closed_at_not_before_created_at(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=300, out_dir=tmp_path)
    with (tmp_path / "nivara_synthetic_v1.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["closed_at"]:
                created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
                closed = datetime.fromisoformat(row["closed_at"].replace("Z", "+00:00"))
                assert closed >= created


def test_fake_pii_tagging_matches_independent_regex(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=400, out_dir=tmp_path)
    with (tmp_path / "nivara_synthetic_v1.csv").open("r", encoding="utf-8") as f_main:
        main_by_ref = {r["complaint_ref"]: r for r in csv.DictReader(f_main)}

    with (tmp_path / "ground_truth.csv").open("r", encoding="utf-8") as f_gt:
        for gt in csv.DictReader(f_gt):
            text = main_by_ref[gt["complaint_ref"]]["text"]
            found = []
            if INDEP_EMAIL_RE.search(text):
                found.append("email")
            if INDEP_ID_RE.search(text):
                found.append("id")
            if INDEP_NAME_RE.search(text):
                found.append("name")
            if INDEP_PHONE_RE.search(text):
                found.append("phone")
            assert ";".join(sorted(found)) == gt["fake_pii_types"]


def test_e1_p1_volume_and_repeat_rate_drop_after_d(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=1000, out_dir=tmp_path)
    meta = json.loads((tmp_path / "ground_truth_meta.json").read_text(encoding="utf-8"))
    d_dt = datetime.fromisoformat(meta["e1_date_d"].replace("Z", "+00:00"))

    with (tmp_path / "nivara_synthetic_v1.csv").open("r", encoding="utf-8") as f_main:
        main_by_ref = {r["complaint_ref"]: r for r in csv.DictReader(f_main)}

    before_repeats = []
    after_repeats = []
    with (tmp_path / "ground_truth.csv").open("r", encoding="utf-8") as f_gt:
        for gt in csv.DictReader(f_gt):
            if gt["true_cluster_id"] == "CLUSTER_P1":
                created = datetime.fromisoformat(
                    main_by_ref[gt["complaint_ref"]]["created_at"].replace("Z", "+00:00")
                )
                is_rep = gt["is_planted_repeat"] == "true"
                if created <= d_dt:
                    before_repeats.append(is_rep)
                else:
                    after_repeats.append(is_rep)

    assert len(before_repeats) > len(after_repeats)
    assert (sum(after_repeats) / len(after_repeats)) < (sum(before_repeats) / len(before_repeats))
    assert "p1_location" in meta
    p1_loc = meta["p1_location"]
    assert p1_loc["department"] == "Water Supply"
    assert p1_loc["category"] == "No Water Supply"
    assert p1_loc["block"] == "D1-B1"
    assert p1_loc["wards"] == ["D1-B1-W01", "D1-B1-W02"]


def test_no_p6_in_ground_truth(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=300, out_dir=tmp_path)
    with (tmp_path / "ground_truth.csv").open("r", encoding="utf-8") as f:
        for gt in csv.DictReader(f):
            assert "P6" not in gt["true_cluster_id"]
            assert gt["true_root_cause"] != "HANDOFF_LOOP"


def test_reference_data_departments_match_seed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "test-jwt-secret-key-minimum-32-chars")
    monkeypatch.setenv("SALT_SECRET", "test-salt-secret-key-minimum-32-chars")
    from scripts.seed import DEPARTMENTS as SEED_DEPARTMENTS

    generate_dataset(seed=42, n=100, out_dir=tmp_path)
    ref = json.loads((tmp_path / "reference_data.json").read_text(encoding="utf-8"))
    ref_depts = [d["name"] for d in ref["departments"]]
    seed_depts = [d["name"] for d in SEED_DEPARTMENTS]
    assert ref_depts == seed_depts


def test_validate_outputs_passes(tmp_path: Path) -> None:
    generate_dataset(seed=42, n=1000, out_dir=tmp_path)
    errors = validate_outputs(tmp_path)
    assert errors == []
