# 13 Synthetic Data Specification

*Nivara: how the demo and evaluation data is generated*

## 1. Why synthetic data
Real grievance data is not available to us, and the brief points to de-identified data requested from the department. Synthetic data lets us build, test and demo safely, and it lets us plant known patterns so detection can be measured. It does **not** prove real-world accuracy, and every screen, README and slide must say so.

## 2. Goals
- Realistic enough to exercise every feature (Hindi, English, mixed text, repeats, reopens, spikes).
- Ground truth for evaluation (cluster IDs, root cause labels, repeat chains, spike weeks).
- No real personal data. Any PII-like strings are fake and exist only to test redaction.
- Fully reproducible from a seed.

## 3. Scale and shape

| Item | Default |
|---|---|
| Complaints | About 8,000 (configurable) |
| Time span | 12 months, with the last 8 to 12 weeks usable for a shadow-style comparison |
| Departments | 3 (for example Water Supply, Sanitation and Solid Waste, Social Welfare pensions) |
| Districts | 5 |
| Blocks and wards | Fictional codes such as `D1-B2-W07` |
| Language mix | About 45 percent Hindi, 35 percent English, 20 percent mixed Hinglish |
| Background (non-pattern) complaints | About 60 percent, spread randomly |
| Planted pattern complaints | About 40 percent |

District names may reuse real Madhya Pradesh district names as labels, but ward-level data is fictional, and no statistic is meant to describe any real place. State this in the README.

## 4. File format (CSV columns)

| Column | Type | Notes |
|---|---|---|
| complaint_ref | text | Fake reference; hashed on ingest |
| department | text | One of the three departments |
| category | text | Service category under the department |
| text | text | Complaint text, may contain fake PII for redaction tests |
| district | text | District label |
| block | text | Fictional block code |
| ward | text | Fictional ward code |
| created_at | ISO datetime | Filing time |
| closed_at | ISO datetime or empty | Closure time |
| status | text | open, closed, reopened |
| reopen_count | integer | 0 or more |
| citizen_feedback | integer or empty | 1 to 5 for some closed complaints |

Ground-truth columns live in a **separate** file (`ground_truth.csv`) so the app never sees them: `complaint_ref`, `true_cluster_id`, `true_root_cause`, `true_category`, `is_planted_repeat`, `fake_pii_types`. Companion files in `data/output/` include `ground_truth_meta.json` (seed, end date, E1 date `D`, and summary counts), `splits.csv`, and `reference_data.json`.

## 5. Planted patterns

| ID | Scenario | Planted cause | What is planted |
|---|---|---|---|
| P1 | Water supply stops every few weeks in two wards | INFRA_FAULT | Chain of complaints, each closed in about 2 days, return within 3 weeks (fast-close-return) |
| P2 | Pension not credited in one block | PROCESS_DELAY | Long close times above the service standard; many reopens |
| P3 | Garbage not collected on schedule in a ward | STAFF_SHORTAGE | Steady repeats; closures say vehicle sent; text mentions fewer workers |
| P4 | Scheme eligibility confusion across a district | RULE_CONFUSION | Many first-time complaints with similar misunderstanding, closed with the same explanation |
| P5 | Status complaints: no update received | POOR_COMMUNICATION | Text mentions no information; feedback scores low |
| P6 | Complaint passes between two departments | HANDOFF_LOOP (deferred: not generated in v1, see doc 05 §2.9) | Same issue appears under two departments with related text |
| P7 | Closed without a visit | FIELD_VERIFICATION_GAP | Very short close time, high reopen rate |
| P8 | Sudden spike in one ward over two weeks | INFRA_FAULT | Volume rises well above baseline for a short period (tests alerts) |
| P9 | Unclear or noisy complaints | OTHER_UNCLEAR | Vague text, no clear pattern |

**Planted intervention effect (E1).** On P1, the generator picks a date D at least 10 weeks before the end of the data. After D, complaint volume in the P1 wards falls by about 60 percent and fast-close-return stops. `ground_truth.csv` records D. The effect is planted by construction, so the demo shows that the before-and-after mechanism works, not that an intervention works.

Each planted pattern has several variants of wording, spread over time, across Hindi, English and mixed text.

## 6. Text generation approach
1. Write 8 to 15 hand-made templates per scenario in each language style (Hindi in Devanagari, English, Hinglish in Roman script).
2. Fill templates with slots (place, duration, service word) and add small spelling and phrasing noise.
3. Optionally use an LLM to paraphrase a sample for variety; review a sample by hand, and never include real people's text.
4. Keep complaints short and realistic (one to four sentences).

Example style (illustrative):
- Hindi: `वार्ड 7 में पिछले तीन दिन से पानी की सप्लाई बंद है।`
- English: `No water supply in Ward 7 for three days, same problem as last month.`
- Hinglish: `Ward 7 mein paani nahi aa raha, complaint pehle bhi ki thi.`

## 7. Time and closure behavior
- Daily volume has a weekday pattern with some noise.
- Close times follow a skewed distribution; each category has a service standard.
- Pattern-specific behavior (for example P1 fast closure then return, P2 long delays) overrides the default.
- Some complaints stay open; some reopen once or twice.
- Feedback scores exist for about a third of closed complaints, lower for P5 and P7.

## 8. Fake PII for redaction tests
About 8 percent of complaints include fake identifying strings, for example invented phone numbers in several formats, 12-digit ID-like numbers, fake emails, and a name cue such as `mera naam Rohan hai`. All values are clearly invented and never match real people. These rows are tagged in `ground_truth.csv` so redaction recall can be measured.

## 9. Splits
- **Train set** (70 percent) for the category classifier.
- **Held-out test set** (30 percent) never used for tuning thresholds.
- A small **hand-checked fixture** (about 50 rows) for unit tests with known answers.
- A **tiny upload sample** (about 100 rows) for the live demo upload.

## 10. Validation checks (run after generation)
- Row count, column types and required fields are correct.
- `closed_at` is never before `created_at`.
- Language mix is within a few points of the targets.
- Each planted pattern has the intended size and timing (for example P8 shows a clear spike).
- Fake PII rate is as intended and every instance is tagged.
- Same seed produces identical output.
- A manual read of 30 random rows finds no unrealistic or offensive text and no real personal data.
- P1 repeat rate is measurably lower after D than before it.
- Ground truth contains no P6 rows.

## 11. Seeding the app
The seed script creates departments, categories, service standards, taxonomy, three demo users, and loads the CSV through the normal ingest path so redaction and validation run exactly as in production. Running `seed.py --run-pipeline` creates the precomputed embeddings and cluster results for the demo.

The seed script also creates one intervention on the P1 cluster (using `--demo-intervention`, reading `e1_date_d` and `p1_location` from `ground_truth_meta.json`, selecting the largest matching cluster in P1's department, category, and location; if `p1_location` is missing or no unique cluster matches, nothing is created): the INFRA_FAULT template, status `done`, created at D (`created_at = D`, `closed_at = D`). Its `baseline_repeat_rate` and `post_repeat_rate` are computed by the interventions service from equal windows before and after D (default 8 weeks each, a config value) and are never hardcoded. The intervention is labeled synthetic.

## 12. Ethics and labeling
- Label data as synthetic in the UI, README, slides and the CSV filename (for example `nivara_synthetic_v1.csv`).
- Do not present metrics from this data as real-world performance.
- When real data becomes available, follow the department's approval and de-identification rules outside this project.
