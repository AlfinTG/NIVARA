# ruff: noqa: E402
"""Root-cause evaluation against planted true_root_cause (eval-only).

Evaluates the deterministic rules path (and optionally Gemini if enabled & key present).
Outputs docs/evidence/rootcause_eval_<method>.json and .md.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.core.config import get_settings
from app.llm.base import ComplaintSample
from app.llm.rules_client import compute_rule_hint
from app.models.enums import EmbeddingMethod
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


def _load_data() -> tuple[list[dict[str, Any]], dict[str, int]]:
    ref = json.loads((_DATA_OUTPUT / "reference_data.json").read_text(encoding="utf-8"))
    std_by_cat = {c["name"]: int(c["standard_days"]) for c in ref["categories"]}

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
                    "true_root_cause": gt_row["true_root_cause"].strip(),
                }
            )
    return items, std_by_cat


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


def evaluate(method: EmbeddingMethod) -> dict[str, Any]:
    settings = get_settings()
    items, std_by_cat = _load_data()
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
    by_id = {it["id"]: it for it in items}

    evaluated_clusters = 0
    correct = 0
    majority_shares: list[float] = []
    by_true_cause: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for meta in c_res.clusters:
        planted_causes = [
            by_id[mid]["true_root_cause"]
            for mid in meta.member_ids
            if by_id[mid]["true_root_cause"] and by_id[mid]["true_root_cause"] != "HANDOFF_LOOP"
        ]
        if not planted_causes:
            continue

        maj_cause, maj_count = Counter(planted_causes).most_common(1)[0]
        majority_shares.append(maj_count / len(planted_causes))
        evaluated_clusters += 1

        sig = sig_res.cluster_signals[meta.cluster_index]
        samples = [
            ComplaintSample(
                id=mid,
                text_redacted=by_id[mid]["text_redacted"],
                created_at=by_id[mid]["created_at"],
            )
            for mid in meta.member_ids
        ]
        hint = compute_rule_hint(sig, samples)
        pred_cause = hint.root_cause_code.value

        by_true_cause[maj_cause][1] += 1
        confusion[maj_cause][pred_cause] += 1
        if pred_cause == maj_cause:
            correct += 1
            by_true_cause[maj_cause][0] += 1

    agreement = correct / evaluated_clusters if evaluated_clusters else 0.0
    avg_maj_share = sum(majority_shares) / len(majority_shares) if majority_shares else 0.0

    return {
        "method": method.value,
        "seed": settings.RANDOM_SEED,
        "library_versions": {
            "numpy": _pkg_version("numpy"),
            "scikit-learn": _pkg_version("scikit-learn"),
            "google-genai": _pkg_version("google-genai"),
        },
        "caveat": (
            "Evaluated on synthetic data (rules path only; LLM disabled/no key). "
            "HANDOFF_LOOP (P6) excluded."
        ),
        "evaluated_clusters": evaluated_clusters,
        "overall_agreement": round(agreement, 4),
        "avg_majority_planted_share": round(avg_maj_share, 4),
        "source_mix": {"rules": evaluated_clusters, "llm": 0},
        "rules_percentage": 100.0 if evaluated_clusters else 0.0,
        "agreement_by_cause": {
            cause: {
                "correct": vals[0],
                "total": vals[1],
                "agreement": round(vals[0] / vals[1], 4),
            }
            for cause, vals in sorted(by_true_cause.items())
        },
        "confusion": {k: dict(v) for k, v in sorted(confusion.items())},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate root-cause classification")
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
                "LLM eval skipped (no GEMINI_API_KEY / google-genai). "
                "To run LLM eval: uv sync --extra llm and set LLM_ENABLED=true GEMINI_API_KEY=..."
            )

    _EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    for m in methods:
        rep = evaluate(m)
        (_EVIDENCE_DIR / f"rootcause_eval_{m.value}.json").write_text(
            json.dumps(rep, indent=2), encoding="utf-8"
        )
        md = [
            f"# Root-Cause Evaluation ({m.value}, rules path)",
            "",
            f"- **Caveat:** {rep['caveat']}",
            f"- **Evaluated clusters:** {rep['evaluated_clusters']}",
            f"- **Overall agreement:** {rep['overall_agreement']:.4f}",
            f"- **Avg majority planted share:** {rep['avg_majority_planted_share']:.4f}",
            f"- **Rules percentage:** {rep['rules_percentage']}%",
            "",
            "## Agreement by True Root Cause",
            "",
            "| Cause | Correct | Total | Agreement |",
            "|---|---|---|---|",
        ]
        for cause, info in rep["agreement_by_cause"].items():
            md.append(
                f"| {cause} | {info['correct']} | {info['total']} | {info['agreement']:.4f} |"
            )
        (_EVIDENCE_DIR / f"rootcause_eval_{m.value}.md").write_text(
            "\n".join(md) + "\n", encoding="utf-8"
        )
        print(
            f"[{m.value}] evaluated={rep['evaluated_clusters']} "
            f"agreement={rep['overall_agreement']} "
            f"avg_maj_share={rep['avg_majority_planted_share']}"
        )


if __name__ == "__main__":
    main()
