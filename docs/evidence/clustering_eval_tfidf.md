# Clustering Evaluation (tfidf)

- **Seed:** 42 (dataset seed: 42)
- **Chosen `CLUSTER_DISTANCE_THRESHOLD` (tuned on train only):** 0.8
- **Versions:** `{"numpy": "2.5.5", "scikit-learn": "1.9.1", "sentence-transformers": "not-installed"}`
- **Caveat:** Metrics are measured on synthetic data (nivara_synthetic_v1.csv) and demonstrate pipeline behavior, not real-world accuracy. Unclustered planted rows are treated as singleton labels for ARI and purity.

## Train Threshold Sweep

| Threshold | ARI | Purity | Planted Recall | Contamination | Clusters |
|---|---|---|---|---|---|
| 0.25 | 0.0735 | 1.0000 | 0.9847 | 0.6272 | 390 |
| 0.30 | 0.0749 | 1.0000 | 0.9949 | 0.6282 | 368 |
| 0.35 | 0.0754 | 1.0000 | 0.9980 | 0.6316 | 359 |
| 0.40 | 0.0754 | 1.0000 | 0.9980 | 0.6359 | 356 |
| 0.45 | 0.0754 | 1.0000 | 0.9980 | 0.6380 | 350 |
| 0.50 | 0.0764 | 1.0000 | 0.9980 | 0.6396 | 346 |
| 0.55 | 0.0764 | 1.0000 | 0.9980 | 0.6402 | 341 |
| 0.60 | 0.0801 | 1.0000 | 0.9980 | 0.6406 | 332 |
| 0.65 | 0.0905 | 1.0000 | 0.9980 | 0.6408 | 314 |
| 0.70 | 0.1209 | 1.0000 | 0.9995 | 0.6411 | 283 |
| 0.75 | 0.1399 | 1.0000 | 0.9995 | 0.6417 | 252 |
| 0.80 | 0.1901 | 1.0000 | 1.0000 | 0.6432 | 201 |

## Test Split Metrics

- **ARI (planted):** 0.1727
- **Purity (planted):** 1.0000
- **Planted Recall:** 0.9917
- **Contamination (background share):** 0.6345
- **Clusters:** 161 (clustered rows: 2293)
- **P1 and P8 merged:** False
- **Merged planted groups:** `[]`

## Planted Pattern Breakdown (Test Split)

| Pattern | Predicted Clusters & Counts | Location Levels |
|---|---|---|
| CLUSTER_P1 | `{"C127": 19, "C128": 17, "C131": 6, "C135": 27, "C137": 9, "C138": 26, "C139": 6, "C136": 2, "C144": 9, "C133": 13, "C145": 4}` | `{"C127": "block", "C128": "block", "C131": "ward", "C135": "block", "C137": "block", "C138": "block", "C139": "block", "C136": "district", "C144": "ward", "C133": "district", "C145": "ward"}` |
| CLUSTER_P2 | `{"C91": 5, "C92": 25, "C93": 5, "C94": 12, "C97": 14, "C98": 19, "C100": 7, "C102": 12, "C105": 13, "C106": 6, "C107": 8, "C99": 5, "C108": 4, "C109": 5}` | `{"C91": "district", "C92": "block", "C93": "district", "C94": "block", "C97": "district", "C98": "block", "C100": "block", "C102": "block", "C105": "block", "C106": "block", "C107": "block", "C99": "district", "C108": "block", "C109": "ward"}` |
| CLUSTER_P3 | `{"C23": 17, "C24": 13, "C27": 9, "C28": 25, "C29": 10, "C33": 5, "C30": 10, "C39": 9, "C40": 5, "C35": 10, "C41": 11, "C43": 10, "C31": 2}` | `{"C23": "ward", "C24": "ward", "C27": "ward", "C28": "ward", "C29": "ward", "C33": "district", "C30": "district", "C39": "ward", "C40": "district", "C35": "district", "C41": "ward", "C43": "ward", "C31": "district"}` |
| CLUSTER_P4 | `{"C74": 18, "C76": 11, "C77": 17, "C78": 21, "C79": 7, "C80": 10, "C81": 10, "C82": 13, "C83": 7, "C85": 13, "unclustered": 4, "C87": 7}` | `{"C74": "district", "C76": "district", "C77": "district", "C78": "district", "C79": "district", "C80": "block", "C81": "district", "C82": "district", "C83": "district", "C85": "district", "C87": "district"}` |
| CLUSTER_P5 | `{"C56": 16, "C59": 21, "C64": 38, "C65": 12, "C66": 12, "C68": 6, "C57": 4, "C70": 5, "C62": 11}` | `{"C56": "ward", "C59": "ward", "C64": "ward", "C65": "ward", "C66": "ward", "C68": "district", "C57": "district", "C70": "ward", "C62": "district"}` |
| CLUSTER_P7 | `{"C0": 14, "C2": 17, "C4": 20, "C6": 8, "C9": 22, "C10": 11, "C14": 7, "C17": 10, "C19": 6, "C20": 6, "C21": 3}` | `{"C0": "ward", "C2": "ward", "C4": "ward", "C6": "ward", "C9": "ward", "C10": "ward", "C14": "ward", "C17": "ward", "C19": "ward", "C20": "ward", "C21": "ward"}` |
| CLUSTER_P8 | `{"C148": 5, "C150": 7, "C156": 5, "C157": 6, "C151": 6, "C158": 6, "C155": 2, "C160": 4, "unclustered": 3}` | `{"C148": "ward", "C150": "district", "C156": "ward", "C157": "ward", "C151": "district", "C158": "ward", "C155": "district", "C160": "ward"}` |
