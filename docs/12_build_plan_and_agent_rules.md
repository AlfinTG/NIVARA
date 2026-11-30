# 12 Build Plan & Agent Rules

*Nivara: development phases and AI coding-agent instructions*

## 1. How to use this document
Part A is the build plan. Part B is the rules file for AI coding tools (save it as `AGENTS.md` in the repository root, and copy to the tool's own rules file if it needs a different name, for example Cursor rules). Documents 02 to 11 are the source of truth. If code and documents disagree, fix one of them on purpose and say which.

# Part A: Build plan

Time limit and team size are not confirmed. Phases are ordered by value. If time runs short, stop after Phase 7 and move to polish and submission.

## Phase 0: Setup
- Create the repository, folder structure (document 04), `.gitignore`, `.env.example`, `AGENTS.md`.
- Put documents 02 to 13 in `docs/`.
- Set up ruff, pytest, ESLint, Vitest, pre-commit.
- **Done when:** empty backend and frontend both start, lint and an empty test run pass.

## Phase 1: Foundation
- Config object, database models, migrations, seed for roles and taxonomy.
- Auth: login, JWT, role and district checks, health route.
- **Done when:** auth and role tests pass.

## Phase 2: Synthetic data
- Generator and sample CSV as defined in document 13, with a held-out labeled set.
- Includes the planted intervention effect E1 and its validation checks.
- **Done when:** validation checks from document 13 pass.

## Phase 3: Ingest and redaction
- CSV validation, row error report, redaction, language tagging, storage.
- **Done when:** redaction and ingest tests pass, and a stored row is verified to contain no PII.

## Phase 4: Embeddings and clustering
- Embedding service with cache and TF-IDF fallback; block-wise clustering; minimal pipeline run (`POST /api/v1/pipeline/run`, `GET /api/v1/pipeline/runs`) for embed and cluster only.
- **Done when:** planted groups are recovered (report the real ARI and purity).

## Phase 5: Signals and root cause
- Repeat, reopen, fast-close-return, trend rules (with alerts evaluation); LLM adapter with rule-based version; validation and fallback; audit writes; creates the E1 intervention in the seed. Alert routes and UI stay in Phase 8.
- **Done when:** signal fixtures match hand calculations; invalid model output falls back; pipeline runs with the LLM off.

## Phase 6: Core UI
- Backend cluster read (`GET /clusters`, `GET /clusters/{id}`, `GET /clusters/{id}/evidence`) and review (`POST /clusters/{id}/reviews`) routes.
- Sign in, Overview queue, Clusters list, Cluster detail with evidence and review controls.
- **Done when:** a user can go from the queue to a reviewed cluster with the keyboard only.

## Phase 7: Intervention loop (MVP complete)
- Intervention creation from templates, status flow, board, before and after repeat rate (live-created interventions remain baseline-only because synthetic data ends in the past; only seeded E1 shows post-window rates).
- **Done when:** the full demo path works end to end on seed data.

## Phase 8: Extras (Implemented: Tasks 8.1–8.4)
- **8.1 Audit log:** `GET /api/v1/audit` (admin only, read-only, allow-list scrubbed `output_snapshot`) and `AuditLogPage.tsx`.
- **8.2 Alerts:** `GET /api/v1/alerts`, `POST /api/v1/alerts/{id}/acknowledge` (idempotent, audit-logged, officer district-scoped), `AlertsPage.tsx`, and `AlertsSidePanel.tsx` on Overview. Known limitation: `users` has no `department` field, so supervisors see all alerts.
- **8.3 Metrics:** `GET /api/v1/metrics` (five measures with formulas, window, counts, `synthetic: true`; classification agreement read from `docs/evidence/rootcause_eval_tfidf.json` or `"not yet measured"` when missing) and `MetricsPage.tsx`.
- **8.4 Map:** `GET /api/v1/geo/repeat-intensity` (role-scoped, includes low-count areas) and `MapPage.tsx` (shaded grid + identical data table; no Leaflet because ward codes are fictional and no coordinates exist).
- Optional: cross-department pass for HANDOFF_LOOP and generator pattern P6, only if time remains.
- **Done when:** each has tests and the table alternatives exist.

## Phase 9: Quality pass
- Accessibility checks and fixes, security checks (audits, upload limits, rate limits), test coverage report, code cleanup.
- **Done when:** results are recorded in `docs/evidence/`.

## Phase 10: Deploy and submit
- Deploy per document 11, smoke tests, README, slides, backup recording.
- **Done when:** the deployed link passes smoke tests and the submission checklist in document 10 is complete.

## Time split (suggested)
About 15 percent on Phases 0 to 2, 45 percent on Phases 3 to 7, 15 percent on Phase 8, 10 percent on Phase 9, 15 percent on Phase 10. Freeze new features before the last stretch.

## Working method
Understand, document, implement, test, review, improve. One small task per prompt or commit. After each task, run the relevant tests and record the result.

# Part B: AGENTS.md (rules for AI coding agents)

See `AGENTS.md` in the root of this archive. It is the same text as Part B, ready to copy into the repository.
