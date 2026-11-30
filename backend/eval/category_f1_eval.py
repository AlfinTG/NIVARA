"""Evaluate category classification macro F1 on the synthetic 70/30 split with a TF-IDF baseline."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score


def load_dataset(data_dir: Path) -> tuple[list[str], list[str], list[str], list[str]]:
    """Load redacted-style complaint text, true_category, and train/test split."""
    splits: dict[str, str] = {}
    with (data_dir / "splits.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            splits[row["complaint_ref"]] = row["split"]

    truth: dict[str, str] = {}
    with (data_dir / "ground_truth.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            truth[row["complaint_ref"]] = row["true_category"]

    x_train, y_train, x_test, y_test = [], [], [], []
    with (data_dir / "nivara_synthetic_v1.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ref = row["complaint_ref"]
            label = truth[ref]
            if splits[ref] == "train":
                x_train.append(row["text"])
                y_train.append(label)
            else:
                x_test.append(row["text"])
                y_test.append(label)
    return x_train, y_train, x_test, y_test


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    data_dir = repo_root / "data" / "output"
    evidence_dir = repo_root / "docs" / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    x_train, y_train, x_test, y_test = load_dataset(data_dir)
    vec = TfidfVectorizer(ngram_range=(1, 2), max_features=20000)
    x_tr_vec = vec.fit_transform(x_train)
    x_te_vec = vec.transform(x_test)

    clf = LogisticRegression(max_iter=1000, random_state=42)
    clf.fit(x_tr_vec, y_train)
    y_pred = clf.predict(x_te_vec)

    macro_f1 = round(float(f1_score(y_test, y_pred, average="macro")), 4)
    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)

    payload = {
        "synthetic": True,
        "model": "TfidfVectorizer(ngram_range=(1,2), max_features=20000) + LogisticRegression",
        "train_count": len(x_train),
        "test_count": len(x_test),
        "macro_f1": macro_f1,
        "weighted_f1": round(float(report["weighted avg"]["f1-score"]), 4),
        "per_category_f1": {
            k: round(float(v["f1-score"]), 4)
            for k, v in sorted(report.items())
            if isinstance(v, dict) and k not in {"macro avg", "weighted avg"}
        },
    }
    (evidence_dir / "category_f1_tfidf.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# Category Classification Baseline (TF-IDF + LogisticRegression)",
        "",
        "- **Caveat:** Evaluated on synthetic data (`nivara_synthetic_v1.csv` 70/30 "
        "`splits.csv`); does not represent real-world accuracy.",
        f"- **Train / Held-out test:** {len(x_train)} / {len(x_test)}",
        f"- **Macro F1:** {macro_f1:.4f}",
        f"- **Weighted F1:** {payload['weighted_f1']:.4f}",
        "",
        "| Category | F1 |",
        "|---|---|",
    ]
    for cat, score in payload["per_category_f1"].items():
        lines.append(f"| {cat} | {score:.4f} |")
    (evidence_dir / "category_f1_tfidf.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Macro F1: {macro_f1:.4f} (train={len(x_train)}, test={len(x_test)})")


if __name__ == "__main__":
    main()
