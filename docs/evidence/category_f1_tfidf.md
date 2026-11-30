# Category Classification Baseline (TF-IDF + LogisticRegression)

- **Caveat:** Evaluated on synthetic data (`nivara_synthetic_v1.csv` 70/30 `splits.csv`); does not represent real-world accuracy.
- **Train / Held-out test:** 5601 / 2399
- **Macro F1:** 0.9530
- **Weighted F1:** 0.9558

| Category | F1 |
|---|---|
| Application Status Inquiry | 0.9613 |
| Billing & Meter Issue | 0.9153 |
| Contaminated Water | 0.9453 |
| Drainage Blockage | 0.9526 |
| Eligibility & Verification | 0.9733 |
| Garbage Collection Delay | 0.9682 |
| No Water Supply | 0.9408 |
| Pension Not Credited | 0.9726 |
| Pipe Leakage & Burst | 0.9504 |
| Street Sweeping | 0.9505 |
