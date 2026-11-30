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
- Evaluate with macro F1 on a held-out set. A TF-IDF baseline is reported alongside so the gain is visible.
- Synthetic data inflates scores. We report this plainly.

### 2.6 Near-duplicate and similarity
- Cosine similarity inside blocks of the same department and category.
- Near-duplicate: similarity at or above 0.90 (default, tuned on synthetic validation).
- Block-wise comparison reduces the number of pairs and improves precision.

### 2.7 Recurrence clustering
- Agglomerative clustering, average linkage, cosine distance with a threshold (not a fixed cluster count).
- Clusters are further split or labeled by location (ward and block) and time window so that a service problem in one ward is separate from the same problem elsewhere.
- Minimum cluster size of 3 for a pattern to be reported.
- Quality on planted clusters: adjusted Rand index and purity.

### 2.8 Recurrence and resolution-quality signals (computed by code)
- **Repeat rate:** repeats within N days (default 30) after a closure, divided by complaints in the cluster.
- **Reopen rate:** reopened divided by total.
- **Fast-close-return:** closed in under 25 percent of the median close time for that category, then repeated within N days.
- **SLA gap:** actual close days versus the service standard where one exists.
- **Trend:** weekly volume versus baseline mean plus 2 standard deviations, with a minimum count.

### 2.9 Root-cause hypothesis
Taxonomy: STAFF_SHORTAGE, PROCESS_DELAY, INFRA_FAULT, RULE_CONFUSION, POOR_COMMUNICATION, HANDOFF_LOOP, FIELD_VERIFICATION_GAP, MATERIAL_SUPPLY_GAP, OTHER_UNCLEAR.

1. **Rule hints** from signals and keywords (high fast-close-return points to FIELD_VERIFICATION_GAP; repeated mentions of no information point to POOR_COMMUNICATION).
2. **LLM step:** input is the signals plus up to 10 sample redacted complaints. Output must match a JSON schema: `root_cause_code` (enum), `confidence` (0 to 1), `summary` (short), `evidence_ids` (list).
3. **Validation:** code is in the enum; evidence IDs belong to the cluster; summary length is capped. If it fails, use the rule hint, or OTHER_UNCLEAR.
4. **Confidence handling:** below a threshold the UI shows it as a weak hypothesis that needs review.

### 2.10 Intervention suggestion
A mapping table from root-cause code to action templates (for example INFRA_FAULT leads to inspect and repair the recurring fault site, and schedule preventive maintenance). Templates are reviewed text, not generated freely. Officers can edit them.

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
