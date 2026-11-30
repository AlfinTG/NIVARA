# Nivara Synthetic Data

> **Notice:** All data in `data/output/` is **100% synthetic**. District names reuse Madhya Pradesh district labels only; all ward and block codes (for example `D1-B1-W01`) are fictional, and no statistic or pattern describes any real place, office, or person.

## Regenerating the Dataset

Run from the repository root (Python 3.11+, standard library only):

```bash
python -m data.generator.generate --seed 42 --n 8000 --out data/output
```

To validate all generated files against `docs/13_synthetic_data_specification.md` §10:

```bash
python -m data.generator.validate --dir data/output
```

To print 30 random rows for manual inspection:

```bash
python -m data.generator.validate --dir data/output --sample-30
```

## Output Files (`data/output/`)

- `nivara_synthetic_v1.csv`: Main 12-column dataset (no ground-truth columns).
- `ground_truth.csv`: Evaluation labels (`complaint_ref`, `true_cluster_id`, `true_root_cause`, `true_category`, `is_planted_repeat`, `fake_pii_types`).
- `ground_truth_meta.json`: Generation seed, fixed end date, E1 date `D`, and summary counts.
- `splits.csv`: Stratified 70/30 `train`/`test` split by `category`.
- `tiny_upload_sample.csv`: ~100-row valid upload sample with a planted P1 chain and fake PII rows.
- `fixture_50.csv`: Deterministic 50-row fixture covering all generated patterns, 3 languages, statuses, and fake PII rows.
- `reference_data.json`: Departments, categories, service standards, districts, blocks, and wards.

## Main CSV Columns (`nivara_synthetic_v1.csv`)

1. `complaint_ref` — Fake reference ID
2. `department` — Department name
3. `category` — Service category under the department
4. `text` — Complaint text (may contain fake PII)
5. `district` — District label (`D1` = `Bhopal`)
6. `block` — Fictional block code (`D1-B1` .. `D5-B3`)
7. `ward` — Fictional ward code (`D1-B1-W01` .. `D5-B3-W07`)
8. `created_at` — UTC ISO 8601 timestamp
9. `closed_at` — UTC ISO 8601 timestamp or empty
10. `status` — `open`, `closed`, or `reopened`
11. `reopen_count` — Integer >= 0
12. `citizen_feedback` — Integer `1` to `5`, or empty

## Fake PII Patterns (~8% of rows)

Injected purely for redaction testing using clearly invented strings:
- **Phone (`phone`)**: Reserved prefixes `99900` or `98000` followed by 5 digits (e.g., `9990012345`, `+91-99900-12345`, `98000 54321`), plus Devanagari-digit equivalents (e.g., `९९९००१२३४५`).
- **12-digit ID (`id`)**: Space-separated 12-digit numbers starting with `9000`–`9999` (e.g., `9123 4567 8901`).
- **Email (`email`)**: Reserved example domains only (`citizen<digits>@example.com` or `@example.org`).
- **Name cue (`name`)**: Explicit phrase cues (`my name is <Name>`, `mera naam <Name> hai`, `मेरा नाम <Name> है`).
