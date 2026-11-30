# Nivara | निवार

**Fix the cause, not just the complaint.**

Nivara is an advisory analytics layer for public grievance redressal. It detects recurring citizen complaint patterns, proposes root-cause hypotheses backed by cited evidence, recommends preventive interventions, and tracks whether repeat rates drop after action is taken.

> **Synthetic Data & Fictional Geography Notice:** All demo data in this repository is **synthetic** (`nivara_synthetic_v1.csv`). Ward and block codes (e.g., `D1-B1-W01`) are **fictional** and do not represent real places or real citizen grievances.

---

## Deployed Links (Cloud Run)

- **Frontend UI:** `<FRONTEND_CLOUD_RUN_URL>`
- **Backend API:** `<BACKEND_CLOUD_RUN_URL>` (health check: `<BACKEND_CLOUD_RUN_URL>/health`)

### Demo Accounts (Synthetic Data Only)

| Role | Email | Password | Scope |
|---|---|---|---|
| District Officer | `officer@nivara.gov.in` | `XsM0HmfY6VOS3JX7` | Own district (`Bhopal`) |
| Department Supervisor | `supervisor@nivara.gov.in` | `XsM0HmfY6VOS3JX7` | Own department (`Water Supply`), all districts |
| Admin / Auditor | `admin@nivara.gov.in` | `XsM0HmfY6VOS3JX7` | All data, read-focused + audit log |

*(Rotate `DEMO_USER_PASSWORD` after judging/evaluation.)*

---

## Problem Statement & Feature Map

| Problem Need | Nivara Feature |
|---|---|
| Identify recurring systemic failures instead of treating every complaint as isolated | Block-wise clustering (`TF-IDF` fallback / `multilingual-e5-small`), impact ranking (`size × repeat_rate`), and **Overview** "Fix First" queue |
| Detect premature/ineffective closures | Recurrence signals: **Repeat rate**, **Reopen rate**, and **Closed-but-returned rate** |
| Understand *why* complaints repeat without black-box guesses | Evidence-cited **Root-Cause Hypothesis** from a fixed 9-code taxonomy with confidence score and deterministic rules fallback |
| Turn insights into preventive action and verify outcomes | **Interventions Board** (`Proposed → Accepted → In progress → Done`) with equal-window before/after repeat-rate measurement |
| Spot emerging spikes early | Automated **Trend Alerts** (`spike`, `repeat_surge`, `fast_close_return`) with acknowledgement |
| Inspect area concentration without leaking PII | Redacted complaint evidence, schematic **Tile Map** + sortable data table, and **Audit Log** |

---

## Architecture

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2, Alembic, Pydantic Settings, bcrypt + PyJWT auth, scikit-learn (TF-IDF + agglomerative clustering), optional Gemini API (`google-genai`) with deterministic rule-based fallback.
- **Database:** PostgreSQL (Neon with `sslmode=require` in production; SQLite supported for local development).
- **Frontend:** React 18, TypeScript, Vite, React Router, Nginx (`8080`) for Cloud Run container serving.

---

## Local & Docker Compose Setup

### Option 1: Docker Compose

1. Copy `.env.example` to `.env` and fill required values (`JWT_SECRET`, `SALT_SECRET`, `DEMO_USER_PASSWORD`).
2. Start PostgreSQL, backend (`8080`), and frontend (`8081`):
   ```powershell
   docker compose up --build
   ```
3. Run migrations and seed synthetic data:
   ```powershell
   docker compose exec backend alembic upgrade head
   docker compose exec backend python scripts/seed.py --load-sample --run-pipeline --demo-intervention
   ```

### Option 2: Local Dev Servers

1. **Backend** (from repo root):
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   backend\.venv\Scripts\python.exe backend\scripts\seed.py --load-sample --run-pipeline --demo-intervention
   backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```
2. **Frontend**:
   ```powershell
   npm --prefix frontend install
   npm --prefix frontend run dev -- --port 5173
   ```

---

## Running Tests & Quality Checks

- **Backend tests** (from `backend/`):
  ```powershell
  backend\.venv\Scripts\python.exe -m pytest -q
  ```
- **Backend lint** (from `backend/`):
  ```powershell
  backend\.venv\Scripts\python.exe -m ruff check .
  ```
- **Data generator tests** (from repo root):
  ```powershell
  $env:PYTHONPATH = "data"
  backend\.venv\Scripts\python.exe -m pytest data/tests -q
  ```
- **Frontend tests, lint, and build**:
  ```powershell
  npm --prefix frontend test
  npm --prefix frontend run lint
  npm --prefix frontend run build
  ```

---

## Recorded Test & Evaluation Results

All evaluation figures below come from saved runs on synthetic data (`docs/evidence/`):

- **Backend test suite** (`docs/evidence/phase9_quality_report.md`): `120 passed, 1 skipped`; `ruff check .` passed.
- **Frontend test suite** (post Phase 10 UI updates): `7 passed (7)` test files, `55 passed (55)` tests (including `jest-axe` checks across all pages); `eslint .` exited `0`; `tsc -b && vite build` exited `0`.
- **Clustering evaluation (`tfidf`)** (`docs/evidence/clustering_eval_tfidf.md`, test split, threshold `0.8`):
  - ARI (planted): `0.1727`
  - Purity (planted): `1.0000`
  - Planted Recall: `0.9917`
  - Contamination (background share): `0.6345`
  - Clusters: `161` (`2293` clustered rows), `P1 and P8 merged: False`
- **Root-cause evaluation (`tfidf`, rules path)** (`docs/evidence/rootcause_eval_tfidf.md`):
  - Evaluated clusters: `226` (`HANDOFF_LOOP` / P6 excluded)
  - Overall agreement: `0.7345` (`100.0%` rules fallback)
- **Repeat & Alert evaluation (`tfidf`)** (`docs/evidence/repeat_alert_eval_tfidf.md`):
  - Repeat overall: `precision: 0.1825`, `recall: 0.6777` (`tp: 1022, fp: 4579, fn: 486`)
  - Spike eval: `p8_spike_recall: 1.0`, `time_to_identify_days: 8.25`, `non_p8_spike_false_alarms: 4`

---

## Limitations

- **Synthetic data only:** Metrics and planted intervention effects (`E1`) demonstrate pipeline behavior, not real-world accuracy.
- **Fictional ward codes:** No geographic coordinates exist; the Map screen is a schematic tile map + data table.
- **Imperfect redaction:** Regex-based PII redaction can miss unstructured names in free text.
- **Supervisor alert scope:** `users` has no `department` field for alert filtering, so supervisors see all alerts.
- **Association, not causation:** Before/after intervention repeat rates measure observational association over equal windows, not causal proof.
