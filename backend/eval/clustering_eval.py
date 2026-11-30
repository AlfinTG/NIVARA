# ruff: noqa: E402
"""Clustering evaluation against planted ground truth (eval-only).

Reads data/output/splits.csv, ground_truth.csv, and nivara_synthetic_v1.csv.
Sweeps CLUSTER_DISTANCE_THRESHOLD on TRAIN split only, then evaluates on TEST split.
Outputs docs/evidence/clustering_eval_<method>.json and .md.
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
from sklearn.metrics import adjusted_rand_score

backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.core.config import get_settings
from app.models.enums import EmbeddingMethod
from app.services.clustering import ClusteringResult, cluster_complaints
from app.services.embedding import embed_texts, embed_tfidf, is_model_available
from app.services.redaction import redact_pii

_REPO_ROOT = backend_dir.parent
_DATA_OUTPUT = _REPO_ROOT / "data" / "output"
_EVIDENCE_DIR = _REPO_ROOT / "docs" / "evidence"

THRESHOLD_SWEEP = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80]


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not-installed"


def _load_dataset(split_name: str) -> list[dict[str, Any]]:
    splits: dict[str, str] = {}
    with (_DATA_OUTPUT / "splits.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            splits[row["complaint_ref"]] = row["split"]

    gt: dict[str, dict[str, str]] = {}
    with (_DATA_OUTPUT / "ground_truth.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            gt[row["complaint_ref"]] = row

    items: list[dict[str, Any]] = []
    with (_DATA_OUTPUT / "nivara_synthetic_v1.csv").open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ref = row["complaint_ref"]
            if splits.get(ref) != split_name:
                continue
            redacted_text, _ = redact_pii(row["text"])
            gt_row = gt[ref]
            items.append(
                {
                    "id": ref,
                    "department": row["department"],
                    "category": row["category"],
                    "text_redacted": redacted_text,
                    "district": row["district"],
                    "block": row["block"] or None,
                    "ward": row["ward"] or None,
                    "created_at": datetime.fromisoformat(row["created_at"]),
                    "true_cluster_id": gt_row["true_cluster_id"].strip(),
                }
            )
    return items


def _embed_items(
    items: list[dict[str, Any]], method: EmbeddingMethod
) -> list[np.ndarray] | np.ndarray:
    if method == EmbeddingMethod.MODEL:
        res = embed_texts([it["text_redacted"] for it in items])
        if res.method != EmbeddingMethod.MODEL:
            raise RuntimeError("Model embedding requested but fell back to tfidf.")
        return res.vectors

    # TF-IDF fitted per (department, category) block
    by_block: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, it in enumerate(items):
        by_block[(it["department"], it["category"])].append(i)

    vecs: list[np.ndarray] = [np.empty(0, dtype=np.float32)] * len(items)
    for idxs in by_block.values():
        block_vecs = embed_tfidf([items[i]["text_redacted"] for i in idxs])
        for local_i, orig_i in enumerate(idxs):
            vecs[orig_i] = block_vecs[local_i]
    return vecs


def _compute_metrics(
    items: list[dict[str, Any]],
    res: ClusteringResult,
) -> dict[str, Any]:
    planted_indices = [i for i, it in enumerate(items) if it["true_cluster_id"]]
    y_true: list[str] = []
    y_pred: list[str] = []
    planted_clustered = 0

    for i in planted_indices:
        it = items[i]
        y_true.append(it["true_cluster_id"])
        cid = res.assignments.get(it["id"])
        if cid is None:
            # Unclustered planted rows are treated as their own singleton labels
            y_pred.append(f"__singleton_{it['id']}")
        else:
            planted_clustered += 1
            y_pred.append(f"C{cid}")

    ari = float(adjusted_rand_score(y_true, y_pred)) if planted_indices else 0.0

    # Purity on planted rows (with singletons for unclustered planted rows)
    pred_groups: dict[str, list[str]] = defaultdict(list)
    for t_lbl, p_lbl in zip(y_true, y_pred, strict=True):
        pred_groups[p_lbl].append(t_lbl)
    purity = (
        sum(max(Counter(lbls).values()) for lbls in pred_groups.values()) / len(y_true)
        if y_true
        else 0.0
    )

    planted_recall = planted_clustered / len(planted_indices) if planted_indices else 0.0

    total_clustered = len(res.assignments)
    bg_clustered = sum(
        1 for it in items if not it["true_cluster_id"] and it["id"] in res.assignments
    )
    contamination = bg_clustered / total_clustered if total_clustered else 0.0

    # Pattern breakdown & merge/fragmentation analysis
    cluster_meta_by_idx = {c.cluster_index: c for c in res.clusters}
    pattern_clusters: dict[str, Counter[str]] = defaultdict(Counter)
    cluster_patterns: dict[int, Counter[str]] = defaultdict(Counter)

    for i in planted_indices:
        it = items[i]
        true_pat = it["true_cluster_id"]
        cid = res.assignments.get(it["id"])
        if cid is None:
            pattern_clusters[true_pat]["unclustered"] += 1
        else:
            pattern_clusters[true_pat][f"C{cid}"] += 1
            cluster_patterns[cid][true_pat] += 1

    pattern_breakdown: dict[str, Any] = {}
    for pat in sorted(pattern_clusters.keys()):
        dist = dict(pattern_clusters[pat])
        assigned_cids = [
            int(k[1:]) for k in dist.keys() if k != "unclustered"
        ]
        loc_levels = {
            f"C{cid}": cluster_meta_by_idx[cid].location_level for cid in assigned_cids
        }
        pattern_breakdown[pat] = {
            "cluster_counts": dist,
            "location_levels": loc_levels,
        }

    merged_groups = [
        {"cluster": f"C{cid}", "patterns": dict(counts)}
        for cid, counts in sorted(cluster_patterns.items())
        if len(counts) > 1
    ]
    p1_p8_merged = any(
        "CLUSTER_P1" in g["patterns"] and "CLUSTER_P8" in g["patterns"]
        for g in merged_groups
    )

    return {
        "ari": round(ari, 4),
        "purity": round(purity, 4),
        "planted_recall": round(planted_recall, 4),
        "contamination": round(contamination, 4),
        "clusters_count": len(res.clusters),
        "clustered_rows": total_clustered,
        "planted_rows": len(planted_indices),
        "p1_p8_merged": p1_p8_merged,
        "merged_groups": merged_groups,
        "pattern_breakdown": pattern_breakdown,
    }


def evaluate_method(method: EmbeddingMethod) -> dict[str, Any]:
    settings = get_settings()
    meta = json.loads((_DATA_OUTPUT / "ground_truth_meta.json").read_text(encoding="utf-8"))

    train_items = _load_dataset("train")
    test_items = _load_dataset("test")

    train_vecs = _embed_items(train_items, method)
    test_vecs = _embed_items(test_items, method)

    sweep_rows: list[dict[str, Any]] = []
    best_thresh = THRESHOLD_SWEEP[0]
    best_score = (-1.0, -1.0)

    for thresh in THRESHOLD_SWEEP:
        res = cluster_complaints(
            ids=[it["id"] for it in train_items],
            vectors=train_vecs,
            department_ids=[it["department"] for it in train_items],
            category_ids=[it["category"] for it in train_items],
            districts=[it["district"] for it in train_items],
            blocks=[it["block"] for it in train_items],
            wards=[it["ward"] for it in train_items],
            created_ats=[it["created_at"] for it in train_items],
            distance_threshold=thresh,
            location_dominance_threshold=settings.LOCATION_DOMINANCE_THRESHOLD,
            random_seed=settings.RANDOM_SEED,
        )
        m = _compute_metrics(train_items, res)
        sweep_rows.append(
            {
                "threshold": thresh,
                "ari": m["ari"],
                "purity": m["purity"],
                "planted_recall": m["planted_recall"],
                "contamination": m["contamination"],
                "clusters_count": m["clusters_count"],
            }
        )
        score = (m["ari"], m["purity"])
        if score > best_score:
            best_score = score
            best_thresh = thresh

    test_res = cluster_complaints(
        ids=[it["id"] for it in test_items],
        vectors=test_vecs,
        department_ids=[it["department"] for it in test_items],
        category_ids=[it["category"] for it in test_items],
        districts=[it["district"] for it in test_items],
        blocks=[it["block"] for it in test_items],
        wards=[it["ward"] for it in test_items],
        created_ats=[it["created_at"] for it in test_items],
        distance_threshold=best_thresh,
        location_dominance_threshold=settings.LOCATION_DOMINANCE_THRESHOLD,
        random_seed=settings.RANDOM_SEED,
    )
    test_metrics = _compute_metrics(test_items, test_res)

    return {
        "method": method.value,
        "seed": settings.RANDOM_SEED,
        "dataset_seed": meta.get("seed"),
        "location_dominance_threshold": settings.LOCATION_DOMINANCE_THRESHOLD,
        "chosen_distance_threshold": best_thresh,
        "library_versions": {
            "numpy": _pkg_version("numpy"),
            "scikit-learn": _pkg_version("scikit-learn"),
            "sentence-transformers": _pkg_version("sentence-transformers"),
        },
        "caveat": (
            "Metrics are measured on synthetic data (nivara_synthetic_v1.csv) and "
            "demonstrate pipeline behavior, not real-world accuracy. Unclustered "
            "planted rows are treated as singleton labels for ARI and purity."
        ),
        "train_sweep": sweep_rows,
        "test_metrics": test_metrics,
    }


def _write_evidence(report: dict[str, Any]) -> None:
    _EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    method = report["method"]
    json_path = _EVIDENCE_DIR / f"clustering_eval_{method}.json"
    md_path = _EVIDENCE_DIR / f"clustering_eval_{method}.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    tm = report["test_metrics"]
    lines = [
        f"# Clustering Evaluation ({method})",
        "",
        f"- **Seed:** {report['seed']} (dataset seed: {report['dataset_seed']})",
        f"- **Chosen `CLUSTER_DISTANCE_THRESHOLD` (tuned on train only):** "
        f"{report['chosen_distance_threshold']}",
        f"- **Versions:** `{json.dumps(report['library_versions'])}`",
        f"- **Caveat:** {report['caveat']}",
        "",
        "## Train Threshold Sweep",
        "",
        "| Threshold | ARI | Purity | Planted Recall | Contamination | Clusters |",
        "|---|---|---|---|---|---|",
    ]
    for row in report["train_sweep"]:
        lines.append(
            f"| {row['threshold']:.2f} | {row['ari']:.4f} | {row['purity']:.4f} | "
            f"{row['planted_recall']:.4f} | {row['contamination']:.4f} | {row['clusters_count']} |"
        )

    lines.extend(
        [
            "",
            "## Test Split Metrics",
            "",
            f"- **ARI (planted):** {tm['ari']:.4f}",
            f"- **Purity (planted):** {tm['purity']:.4f}",
            f"- **Planted Recall:** {tm['planted_recall']:.4f}",
            f"- **Contamination (background share):** {tm['contamination']:.4f}",
            f"- **Clusters:** {tm['clusters_count']} (clustered rows: {tm['clustered_rows']})",
            f"- **P1 and P8 merged:** {tm['p1_p8_merged']}",
            f"- **Merged planted groups:** `{json.dumps(tm['merged_groups'])}`",
            "",
            "## Planted Pattern Breakdown (Test Split)",
            "",
            "| Pattern | Predicted Clusters & Counts | Location Levels |",
            "|---|---|---|",
        ]
    )
    for pat, info in tm["pattern_breakdown"].items():
        lines.append(
            f"| {pat} | `{json.dumps(info['cluster_counts'])}` | "
            f"`{json.dumps(info['location_levels'])}` |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Nivara clustering")
    parser.add_argument(
        "--method",
        choices=["tfidf", "model", "all"],
        default="all",
        help="Embedding method to evaluate",
    )
    args = parser.parse_args()

    methods: list[EmbeddingMethod] = []
    if args.method in ("tfidf", "all"):
        methods.append(EmbeddingMethod.TFIDF)
    if args.method in ("model", "all"):
        if is_model_available():
            methods.append(EmbeddingMethod.MODEL)
        else:
            print(
                "Model evaluation skipped: sentence-transformers/model unavailable. "
                "To run model evaluation: uv sync --extra model && "
                "python eval/clustering_eval.py --method model"
            )

    for m in methods:
        report = evaluate_method(m)
        _write_evidence(report)
        tm = report["test_metrics"]
        print(
            f"[{m.value}] chosen_threshold={report['chosen_distance_threshold']} "
            f"test_ari={tm['ari']} test_purity={tm['purity']} "
            f"recall={tm['planted_recall']} contamination={tm['contamination']} "
            f"p1_p8_merged={tm['p1_p8_merged']}"
        )


if __name__ == "__main__":
    main()
