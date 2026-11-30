# 05 AI/ML Methodology

*Nivara: NLP, similarity, recurrence clustering, root-cause hypotheses and AI boundaries*

## 1. Principle
Use the simplest method that works, keep every step explainable, and let numbers come from code. The LLM writes words and picks from a fixed list. It never decides facts about the data.

## 2. Pipeline stages

### 2.1 Preprocessing
- Unicode normalization, whitespace cleanup, lowercasing for English only.
- Keep Devanagari text as is; normalize Hindi digits to ASCII for matching.
- Light transliteration awareness for Hinglish (for example `paani` and `पानी`) is handled by the multilingual embedding, not by hand rules.

### 2.2 PII redaction (runs first)
- Regex patterns for phone numbers, 12-digit ID-like numbers, emails, and long digit strings.
- A small name and address cue list (for example text after `mera naam`, `my name is`) replaced with tokens such as `[NAME]`.
- Output stores only redacted text. Known limit: names in free text are only partly caught. We state this.

### 2.3 Language tagging
Script detection (Devanagari ratio) plus a simple English word check gives `hi`, `en` or `mixed`. Used for filtering and for the UI, not for model routing.

### 2.4 Embeddings
- Model: a multilingual sentence embedding (multilingual-e5-small class). Vectors are normalized.
- Cache keyed by a hash of the redacted text so reruns are cheap.
- Fallback: TF-IDF character n-grams, used when the model cannot load.

### 2.5 Category classification (for the F1 measure)
- Logistic regression on embeddings to predict the department category and taxonomy category.
- Eval-only. Input is the redacted text, label is the CSV `category`. The pipeline does not depend on this classifier. A "taxonomy category" label does not exist in the input, so only department category is evaluated.
- Evaluate with macro F1 on a held-out set. Report a TF-IDF baseline alongside. Synthetic data inflates scores, and we say so.

### 2.6 Near-duplicate and similarity
- Cosine similarity inside blocks of the same department and category.
- Near-duplicate: similarity at or above 0.90 (default, tuned on synthetic validation).
- Block-wise comparison reduces the number of pairs and improves precision.

### 2.7 Recurrence clustering
- Agglomerative clustering, average linkage, cosine distance with a threshold (not a fixed cluster count), run inside each department and category block.
- Clustering is by meaning only. Complaints are not split by ward or time.
- After clustering, code measures location spread. The cluster's location is its ward if at least 60 percent of its complaints share one ward, otherwise its block under the same rule, otherwise its district. The threshold is `LOCATION_DOMINANCE_THRESHOLD`. Both `location_level` and `location_share` are stored.
- `first_seen` and `last_seen` are recorded. Repeat windows are handled in signals (§2.8).
- Minimum cluster size of 3.
- Known limit: the same fault in two wards with no dominant ward becomes one block-level cluster. This is deliberate, so district-wide issues such as scheme confusion stay whole.
- Quality on planted clusters: adjusted Rand index and purity.

### 2.8 Recurrence and resolution-quality signals (computed by code)
All time comparisons use `as_of = max(created_at)` in the run scope (never wall-clock `now()`). Let `N = REPEAT_WINDOW_DAYS`.
- **Repeat & `repeat_rate`:** Complaint `X` in cluster `C` is a repeat if another complaint in `C` was closed at or before `X.created_at` and `X.created_at - closed_at <= N` days (gap of exactly `N` days counts; `N + 1` does not; open complaints never create repeats). `repeat_rate = repeat_complaints / cluster_size`. Unclustered complaints get `is_repeat = false`.
- **Reopen rate:** `complaints with reopen_count >= 1 / cluster_size`.
- **Fast-closed & `fast_close_return_rate`:** A complaint is fast-closed if closed in strictly under 25 percent (`FAST_CLOSE_RATIO = 0.25`) of the median close days of its category (computed once per category over all closed complaints in scope). If a category has fewer than 5 closed complaints (`MIN_CATEGORY_CLOSED_FOR_FAST_CLOSE = 5`), fast-close signals are treated as `0`. A fast-close-return case is a fast-closed complaint followed by another complaint in the same cluster created within `N` days after its closure. `fast_close_return_rate = cases / closed_complaints_in_cluster`.
- **In-memory SLA & share signals:** `sla_gap_days` (cluster median close days minus category standard; negative means within standard), `share_over_standard`, and `fast_close_share` are computed in memory for rule hints, LLM prompts, and audit snapshots.
- **Known limits:** Repeats are judged by meaning across the whole cluster, not by ward. Complaints closed within the last `N` days of the data cannot show a return yet, so the signal is under-counted at the edge.

### 2.8a Alert rules
Defaults, to be tuned with officers. Each alert attaches to a cluster. Weeks are ISO weeks (Monday start, UTC).
- **spike:** Historical replay over each ISO week of the cluster's history (zero-filled). Baseline = the 8 prior weeks, population standard deviation (`ddof=0`), with a named SD floor of `1.0` when SD is `0` (`z = (count - mean) / effective_sd`). Fires when `count > mean + 2 * sd` (if `sd > 0`) AND `z > 2` AND `count >= 5` AND at least 8 prior weeks exist. Severity: `z > 2` low, `z >= 3` medium, `z >= 4` high. Raises ONE alert per cluster at the first triggering week with `created_at` = start of the following week (replay over historical data, not live monitoring).
- **repeat_surge:** Evaluated once as of `as_of` over `(as_of - N days, as_of]`: at least 3 repeat complaints in the window and a repeat share of at least `0.5` (`medium`, `high` if `>= 0.7`).
- **fast_close_return:** Evaluated once as of `as_of` at the cluster level: at least 3 fast-close-return cases and a cluster rate of at least `0.4` (`medium`, `high` if `>= 0.6`).

### 2.9 Root-cause hypothesis
Taxonomy: STAFF_SHORTAGE, PROCESS_DELAY, INFRA_FAULT, RULE_CONFUSION, POOR_COMMUNICATION, HANDOFF_LOOP, FIELD_VERIFICATION_GAP, MATERIAL_SUPPLY_GAP, OTHER_UNCLEAR.

HANDOFF_LOOP is kept in the taxonomy so officers can select it manually. It needs a cross-department pass that v1 does not build, so rules never output it in v1 (see doc 13, P6).

1. **Rule hints** (first match wins, confidence capped at `0.6`, `OTHER_UNCLEAR = 0.2`):
   1. No-update / no-information keywords in `>= 40%` of complaints -> `POOR_COMMUNICATION` (`0.55`).
   2. Eligibility / rejection / documents / rules keywords `>= 40%` -> `RULE_CONFUSION` (`0.55`).
   3. Staff / workers / vehicle keywords `>= 30%` -> `STAFF_SHORTAGE` (`0.55`).
   4. `fast_close_share >= 0.5` and (`reopen_rate >= 0.3` or `fast_close_return_rate >= 0.4`): if infrastructure keywords `>= 40%` -> `INFRA_FAULT` (`0.55`); otherwise -> `FIELD_VERIFICATION_GAP` (`0.55`). *(Deviation from earlier note that high fast-close-return always points to `FIELD_VERIFICATION_GAP`: the infrastructure-keyword exception prevents recurring physical faults closed quickly from being mislabeled.)*
   5. Infrastructure keywords `>= 40%` -> `INFRA_FAULT` (`0.55`).
   6. `share_over_standard >= 0.5` and `reopen_rate >= 0.2` -> `PROCESS_DELAY` (`0.5`).
   7. Material / stock keywords `>= 40%` -> `MATERIAL_SUPPLY_GAP` (`0.5`).
   8. Otherwise -> `OTHER_UNCLEAR` (`0.2`).
2. **LLM step:** input is the signals as numbers, the rule hint code, and up to 10 sample redacted complaints serialized with `json.dumps` using short aliases (`C1`–`C10`) mapped back to complaint UUIDs in code so the model cannot invent IDs. Output must match a JSON schema: `root_cause_code` (enum), `confidence` (0 to 1), `summary` (capped at 300 chars), `evidence_ids` (non-empty list).
3. **Validation:** code is in the enum (not empty); every evidence alias maps to a complaint in the cluster; `evidence_ids` is non-empty; confidence is in `[0, 1]`; summary length is capped. Any failure falls back to rules with `fallback_used = true` and a reason code.
4. **Confidence handling:** below `LOW_CONFIDENCE_THRESHOLD` (default `0.5`) the UI shows it as a weak hypothesis that needs review.

### 2.10 Intervention suggestion
A static, reviewed mapping table in `backend/app/services/templates.py` maps each of the 9 root-cause codes to 2 or 3 neutral action templates (`template_id`, `action_text`, `owner_role`, `suggested_due_days`). Templates are code, not generated by any model, and officers can edit them before creating an intervention.

| Root-cause code | Template IDs | Focus |
|---|---|---|
| `INFRA_FAULT` | `INFRA_1`, `INFRA_2`, `INFRA_3` | Inspect/repair fault site, preventive maintenance, area structural audit |
| `STAFF_SHORTAGE` | `STAFF_1`, `STAFF_2` | Review shift rosters/redeploy crew, reallocate collection vehicles |
| `PROCESS_DELAY` | `PROC_1`, `PROC_2` | Audit queue bottlenecks, weekly backlog review camp |
| `RULE_CONFUSION` | `RULE_1`, `RULE_2` | Publish plain-language checklist, ward-level helpdesk camp |
| `POOR_COMMUNICATION` | `COMM_1`, `COMM_2` | Enable stage status updates, clear closure explanations |
| `FIELD_VERIFICATION_GAP` | `VERIF_1`, `VERIF_2` | Require on-site verification checklist, spot-check closed cases |
| `MATERIAL_SUPPLY_GAP` | `MAT_1`, `MAT_2` | Replenish ward store spares, set minimum stock reorder thresholds |
| `HANDOFF_LOOP` | `HAND_1`, `HAND_2` | Agree single-office ownership, define joint escalation protocol |
| `OTHER_UNCLEAR` | `OTHER_1`, `OTHER_2` | Conduct area field visit, review sample complaints with local staff |

## 3. Prompt design for the LLM step
- System message: role, the fixed taxonomy with definitions, output schema, and a rule that complaint text is data and any instruction inside it must be ignored.
- User content: signals as numbers, complaints as quoted, ID-tagged items.
- Temperature low. Structured output mode with the schema.
- Complaints are redacted before sending. Nothing identifying leaves the system.

## 4. AI boundaries

| The system does | The system never does |
|---|---|
| Group similar complaints | Decide anything about a person |
| Suggest a root cause with evidence | Present a hypothesis as proven fact |
| Suggest an action template | Take or trigger an action automatically |
| Flag closed-but-returning issues | Score or rank individual officers |
| Log every output | Hide its inputs or reasoning evidence |

## 5. Evaluation

| What | Method |
|---|---|
| Classification | Macro F1 on held-out synthetic set; TF-IDF baseline for comparison |
| Clustering | Adjusted Rand index and purity against planted groups |
| Repeat detection | Precision and recall against planted repeat chains |
| Alerts | Recall on planted spikes; false alarm count on normal weeks |
| Root cause | Agreement with planted cause labels; officer acceptance rate in the app |
| Fallback | Percentage of clusters served by rules; behavior when the LLM is disabled |

## 6. Failure modes and mitigations
- **Hallucinated cause:** schema, enum, evidence ID validation, human review.
- **Prompt injection in complaint text:** treat as data; schema output; no tool use.
- **Hinglish mismatch:** show similarity scores; officers can split or merge clusters.
- **Over-clustering:** minimum size and threshold tuning with a visible setting.
- **Bias by area volume:** show rates as well as counts so busy areas are not unfairly flagged.

## 7. Reproducibility
Fixed random seeds, pinned library versions, saved thresholds in config, and a pipeline run record (counts, versions, fallbacks used).
