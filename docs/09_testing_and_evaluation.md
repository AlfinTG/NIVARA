# 09 Testing & Evaluation

*Nivara: testing strategy and mapping to all six hackathon evaluation criteria*

## 1. Honesty rule
We report only tests that were actually run and numbers that were actually measured. Test and coverage figures in the README must be copied from real runs. Metrics from synthetic data are labeled as such.

## 2. Strategy
A test pyramid: many fast unit tests on services, a smaller set of API integration tests, a few end-to-end checks of the main loop, plus accessibility and security checks. ML parts are evaluated with metrics against planted ground truth.

## 3. Test levels and tools

| Level | Tool | Focus |
|---|---|---|
| Unit (backend) | pytest | Redaction, language tagging, signals, clustering, root-cause validation |
| Integration (backend) | pytest + httpx test client, temporary database | Auth, roles, ingest, pipeline, review, interventions, audit |
| Frontend unit | Vitest + Testing Library | Components, states, keyboard behavior |
| Accessibility | jest-axe, plus a manual keyboard pass | Violations on main pages |
| End-to-end (optional) | Playwright | Upload, run, review, intervene |
| ML evaluation | Scripts in `backend/eval/` | F1, ARI, precision and recall on planted data |
| Static checks | ruff, ESLint, type checks | Style and basic errors |
| Security checks | pip-audit, npm audit, secret scan | Known vulnerabilities, leaked keys |

## 4. Key test cases by module

### Redaction
- Phone numbers in several formats, Hindi digits, 12-digit IDs and emails are removed.
- Text without PII is unchanged.
- Redaction runs before storage (a test checks the database row, not only the function).

### Ingest
- Missing columns, wrong types, oversized files and too many rows are rejected with a clear report.
- A CSV containing formulas or odd characters is parsed safely.

### Clustering and similarity
- Planted near-duplicates share a cluster; clearly different complaints do not.
- Clusters below minimum size are not reported.
- Same input and seed gives the same output.

### Signals
- Hand-built fixtures with known repeat rate, reopen rate and fast-close-return.
- Trend rule fires on a planted spike and stays quiet on normal weeks.

### Root cause
- Invalid enum, unknown evidence ID or overlong summary triggers the fallback.
- A complaint containing an injection attempt does not change the output format or the taxonomy.
- With the LLM disabled the pipeline still completes.

### API and security
- No token returns 401; wrong role returns 403; another district's data is not visible.
- Rate limit returns 429.
- Audit rows are created for AI outputs and reviews; no update or delete route exists for audit.

### Interventions
- Valid status transitions only; baseline stored at creation; post value stored after the follow-up window.

### Frontend
- Each data screen renders loading, empty, error and populated states.
- Cluster detail can be fully operated with the keyboard.
- No critical axe violations on sign in, overview, cluster detail and interventions.

## 5. ML evaluation protocol
- Fixed split of synthetic data into train and held-out sets, with seeds recorded.
- Report macro F1 for category classification with a TF-IDF baseline beside the embedding model.
- Report adjusted Rand index and purity for clustering against planted groups.
- Report precision and recall for repeat chains and spike alerts.
- State clearly that synthetic data results show the pipeline works, not real-world accuracy.
- Report review outcomes as accepted, edited and rejected separately. Do not fold edited into accepted.

## 6. Coverage targets
Aim for strong coverage of service code (a target of about 70 percent or higher), and report the actual number. Do not chase coverage on trivial files.

## 7. Mapping to the six evaluation criteria

| Criterion | What is evaluated | Evidence we will show |
|---|---|---|
| Code Quality | Structure, naming, consistency | Layered folders, type hints, ruff and ESLint clean output, small functions, short README on structure |
| Security | Credentials, validation, safe external data | `.env.example`, no secrets in git, input validation tests, upload limits, redaction tests, auth tests, audit results from pip-audit and npm audit |
| Efficiency | Resource use, no redundancy | Embedding cache, block-wise comparison, pagination, indexed queries, short dependency list, a timing note for the pipeline run |
| Testing | Unit and integration evidence | pytest and Vitest outputs, coverage report, ML evaluation report, CI run if set up |
| Accessibility | Semantic HTML, ARIA, keyboard, contrast | jest-axe results, keyboard walkthrough notes, table alternatives, contrast check |
| Problem Statement Alignment | Addresses the stated challenge | PS-to-feature map, repeat-prevention loop demo, intervention before and after view |

## 8. Acceptance test script (manual, run before submission)
1. Start from a clean database and load seed data.
2. Sign in as officer, supervisor and admin and confirm each sees the right screens.
3. Upload the sample CSV and a bad CSV; confirm results and error report.
4. Run the pipeline; confirm planted clusters appear and the root-cause labels exist.
5. Disable the LLM key; rerun; confirm the fallback works.
6. Review a cluster, create an intervention, mark it done, and confirm before and after values.
7. Confirm audit rows exist for each step.
8. Keyboard-only run through upload, cluster detail and review.
9. Run all automated tests and record real results.

## 9. CI (if time allows)
A simple workflow that runs lint, backend tests, frontend tests and audits on each push, and shows a status badge. Only add the badge if the workflow actually passes.
