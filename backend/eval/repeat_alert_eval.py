# ruff: noqa: E402
"""Repeat detection and alert rules evaluation against planted ground truth (eval-only).

Outputs docs/evidence/repeat_alert_eval_<method>.json and .md.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.core.config import get_settings
from app.models.enums import EmbeddingMethod
from app.services.alerts import evaluate_cluster_alerts
from app.services.clustering import cluster_complaints
from app.services.embedding import embed_texts, embed_tfidf, is_model_available
from app.services.redaction import redact_pii
from app.services.signals import SignalComplaintInput, compute_signals

_REPO_ROOT = backend_dir.parent
_DATA_OUTPUT = _REPO_ROOT / "data" / "output"
_EVIDENCE_DIR = _REPO_ROOT / "docs" / "evidence"


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not-installed"


def _load_all_data() -> tuple[list[dict[str, Any]], dict[str, int], dict[str, Any]]:
    ref = json.loads((_DATA_OUTPUT / "reference_data.json").read_text(encoding="utf-8"))
    std_by_cat = {c["name"]: int(c["standard_days"]) for c in ref["categories"]}
    meta = json.loads((_DATA_OUTPUT / "ground_truth_meta.json").read_text(encoding="utf-8"))

    gt: dict[str, dict[str, str]] = {}
    with (_DATA_OUTPUT / "ground_truth.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            gt[row["complaint_ref"]] = row

    items: list[dict[str, Any]] = []
    with (_DATA_OUTPUT / "nivara_synthetic_v1.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ref_id = row["complaint_ref"]
            gt_row = gt[ref_id]
            redacted, _ = redact_pii(row["text"])
            closed_raw = row["closed_at"].strip()
            items.append(
                {
                    "id": ref_id,
                    "department": row["department"],
                    "category": row["category"],
                    "text_redacted": redacted,
                    "district": row["district"],
                    "block": row["block"] or None,
                    "ward": row["ward"] or None,
                    "created_at": datetime.fromisoformat(row["created_at"]),
                    "closed_at": datetime.fromisoformat(closed_raw) if closed_raw else None,
                    "reopen_count": int(row["reopen_count"]),
                    "true_cluster_id": gt_row["true_cluster_id"].strip(),
                    "is_planted_repeat": gt_row["is_planted_repeat"].strip().lower() == "true",
                }
            )
    return items, std_by_cat, meta


def _embed(items: list[dict[str, Any]], method: EmbeddingMethod) -> list[np.ndarray] | np.ndarray:
    if method == EmbeddingMethod.MODEL:
        res = embed_texts([it["text_redacted"] for it in items])
        if res.method != EmbeddingMethod.MODEL:
            raise RuntimeError("Model unavailable")
        return res.vectors

    by_block: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, it in enumerate(items):
        by_block[(it["department"], it["category"])].append(i)
    vecs: list[np.ndarray] = [np.empty(0, dtype=np.float32)] * len(items)
    for idxs in by_block.values():
        b_vecs = embed_tfidf([items[i]["text_redacted"] for i in idxs])
        for li, oi in enumerate(idxs):
            vecs[oi] = b_vecs[li]
    return vecs


def _prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(prec, 4), "recall": round(rec, 4)}


def evaluate(method: EmbeddingMethod) -> dict[str, Any]:
    settings = get_settings()
    items, std_by_cat, meta = _load_all_data()
    vecs = _embed(items, method)

    c_res = cluster_complaints(
        ids=[it["id"] for it in items],
        vectors=vecs,
        department_ids=[it["department"] for it in items],
        category_ids=[it["category"] for it in items],
        districts=[it["district"] for it in items],
        blocks=[it["block"] for it in items],
        wards=[it["ward"] for it in items],
        created_ats=[it["created_at"] for it in items],
        distance_threshold=settings.CLUSTER_DISTANCE_THRESHOLD,
        location_dominance_threshold=settings.LOCATION_DOMINANCE_THRESHOLD,
        random_seed=settings.RANDOM_SEED,
    )

    sig_inputs = [
        SignalComplaintInput(
            id=it["id"],
            cluster_id=c_res.assignments.get(it["id"]),
            category_id=it["category"],
            created_at=it["created_at"],
            closed_at=it["closed_at"],
            reopen_count=it["reopen_count"],
        )
        for it in items
    ]
    sig_res = compute_signals(
        sig_inputs,
        repeat_window_days=settings.REPEAT_WINDOW_DAYS,
        service_standards_days=std_by_cat,
    )
    alerts = evaluate_cluster_alerts(
        sig_inputs,
        sig_res.cluster_signals,
        sig_res.is_repeat_by_id,
        as_of=sig_res.as_of,
        repeat_window_days=settings.REPEAT_WINDOW_DAYS,
    )

    # Repeat precision/recall overall and per pattern
    tp = fp = fn = 0
    by_pat: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for it in items:
        pred = sig_res.is_repeat_by_id.get(it["id"], False)
        true = it["is_planted_repeat"]
        pat = it["true_cluster_id"] or "background"
        if pred and true:
            tp += 1
            by_pat[pat][0] += 1
        elif pred and not true:
            fp += 1
            by_pat[pat][1] += 1
        elif not pred and true:
            fn += 1
            by_pat[pat][2] += 1

    # Majority pattern per predicted cluster
    cluster_pat_counts: dict[int, Counter[str]] = defaultdict(Counter)
    for it in items:
        cid = c_res.assignments.get(it["id"])
        if cid is not None and it["true_cluster_id"]:
            cluster_pat_counts[cid][it["true_cluster_id"]] += 1

    p8_counts = {
        cid: counts["CLUSTER_P8"]
        for cid, counts in cluster_pat_counts.items()
        if counts["CLUSTER_P8"] > 0
    }
    p8_primary_cid = max(p8_counts, key=lambda k: p8_counts[k]) if p8_counts else None

    spike_start = datetime.fromisoformat(meta["p8_spike_start"])
    spike_end = datetime.fromisoformat(meta["p8_spike_end"])
    p8_spike_alerts = [
        a for a in alerts if a.alert_type == "spike" and a.cluster_id == p8_primary_cid
    ]
    p8_timely = [
        a
        for a in p8_spike_alerts
        if (spike_start - timedelta(weeks=1)) <= a.created_at <= (spike_end + timedelta(weeks=1))
    ]
    time_to_identify_days = (
        round((p8_timely[0].created_at - spike_start).total_seconds() / 86400.0, 2)
        if p8_timely
        else None
    )
    non_p8_spike_false_alarms = sum(
        1 for a in alerts if a.alert_type == "spike" and a.cluster_id not in p8_counts
    )

    alerts_by_pattern: dict[str, dict[str, int]] = defaultdict(
        lambda: {"spike": 0, "repeat_surge": 0, "fast_close_return": 0}
    )
    for a in alerts:
        pat_counts = cluster_pat_counts.get(a.cluster_id)
        maj_pat = pat_counts.most_common(1)[0][0] if pat_counts else "background"
        alerts_by_pattern[maj_pat][a.alert_type] += 1

    return {
        "method": method.value,
        "seed": settings.RANDOM_SEED,
        "library_versions": {
            "numpy": _pkg_version("numpy"),
            "scikit-learn": _pkg_version("scikit-learn"),
        },
        "caveat": (
            "Synthetic data evaluation. Ground-truth is_planted_repeat reflects generator "
            "chain planting, whereas code is_repeat measures any prior cluster closure "
            "within REPEAT_WINDOW_DAYS."
        ),
        "repeat_overall": _prf(tp, fp, fn),
        "repeat_by_pattern": {p: _prf(*vals) for p, vals in sorted(by_pat.items())},
        "spike_eval": {
            "p8_primary_cluster": p8_primary_cid,
            "p8_spike_recall": 1.0 if p8_timely else 0.0,
            "time_to_identify_days": time_to_identify_days,
            "non_p8_spike_false_alarms": non_p8_spike_false_alarms,
        },
        "alerts_by_pattern": dict(sorted(alerts_by_pattern.items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate repeat detection and alerts")
    parser.add_argument("--method", choices=["tfidf", "model", "all"], default="all")
    args = parser.parse_args()

    methods = []
    if args.method in ("tfidf", "all"):
        methods.append(EmbeddingMethod.TFIDF)
    if args.method in ("model", "all"):
        if is_model_available():
            methods.append(EmbeddingMethod.MODEL)
        else:
            print(
                "Model eval skipped (sentence-transformers unavailable). "
                "Run: uv sync --extra model && python eval/repeat_alert_eval.py --method model"
            )

    _EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for m in methods:
        rep = evaluate(m)
        (_EVIDENCE_DIR / f"repeat_alert_eval_{m.value}.json").write_text(
            json.dumps(rep, indent=2), encoding="utf-8"
        )
        md = [
            f"# Repeat & Alert Evaluation ({m.value})",
            "",
            f"- **Caveat:** {rep['caveat']}",
            f"- **Repeat overall:** `{json.dumps(rep['repeat_overall'])}`",
            f"- **Spike eval:** `{json.dumps(rep['spike_eval'])}`",
            f"- **Alerts by pattern:** `{json.dumps(rep['alerts_by_pattern'])}`",
        ]
        (_EVIDENCE_DIR / f"repeat_alert_eval_{m.value}.md").write_text(
            "\n".join(md) + "\n", encoding="utf-8"
        )
        print(
            f"[{m.value}] repeat={rep['repeat_overall']} spike={rep['spike_eval']}"
        )


if __name__ == "__main__":
    main()
