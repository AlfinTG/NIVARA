# 04 Software Architecture

*Nivara: stack, services, API design and repository structure*

## 1. Architecture style
A **modular monolith**: one FastAPI backend with clear internal modules, one React frontend, one database. This is the right size for a hackathon. Microservices would add deployment and debugging cost with no benefit here. Modules are separated so any of them could become a service later.

## 2. Components

| Component | Responsibility |
|---|---|
| Frontend (React + Vite) | Login, upload, dashboard, cluster detail, interventions, map, metrics, audit |
| API layer (FastAPI routers) | Auth, validation, routing, response shaping, rate limits |
| Ingest service | CSV parsing, schema checks, row-level error report |
| Redaction service | Removes PII before anything is stored or sent to a model |
| Language service | Hindi, English or mixed tagging; text normalization |
| Embedding service | Text to vectors, with on-disk cache |
| Clustering service | Block-wise grouping of similar complaints |
| Signals service | Repeat rate, reopen rate, fast-close-return, trend baselines |
| Root-cause service | Rule hints plus constrained LLM call, validation, fallback |
| Intervention service | Action templates, status flow, before/after measurement |
| Audit service | Writes an append-only record of AI outputs and human decisions |
| LLM adapter | One interface; Gemini implementation and rule-based implementation |
| Database (SQLite, Postgres-ready) | Persistent store through SQLAlchemy |

## 3. Data flow
1. Upload arrives at `/ingest/upload` and is validated.
2. Rows pass through redaction, then language tagging.
3. Clean rows are stored.
4. `/pipeline/run` embeds (cached), clusters within each department and category block, and writes clusters.
5. Signals service computes cluster metrics and checks alert rules.
6. Root-cause service builds a prompt from signals and sample redacted complaints, calls the adapter, validates output against a schema, and falls back to rules if invalid.
7. Results are stored and every AI output is written to the audit log.
8. The frontend reads clusters, alerts, map data and metrics.
9. Officer decisions and interventions are written through the API and audited.

## 4. Technology choices

| Layer | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Matches your skills; strong ML libraries |
| API | FastAPI, Pydantic v2 | Typed validation and automatic docs |
| ORM | SQLAlchemy 2 + Alembic | Portable between SQLite and Postgres; migrations |
| Embeddings | sentence-transformers (multilingual-e5-small), TF-IDF fallback | Hindi and English on CPU |
| Clustering | scikit-learn agglomerative | Simple, explainable |
| LLM | Gemini structured output | JSON schema constrained responses |
| Auth | python-jose or PyJWT, passlib bcrypt | Standard |
| Frontend | React, Vite, TypeScript, Recharts | Fast to build, accessible if used carefully. Ward codes are fictional, so a schematic tile map needs no map library. |
| Testing | pytest, httpx, Vitest, jest-axe | Backend, API, UI, accessibility |
| Quality | ruff, ESLint, pre-commit | Code quality score |
| Packaging | Docker, docker-compose | Reproducible run |

Check current versions and APIs in official documentation before pinning.

## 5. API design rules
- REST and JSON; resource nouns; version prefix `/api/v1`.
- Pydantic request and response models for every route.
- Pagination (`limit`, `offset`) on lists, with a hard maximum.
- Consistent error body: `code`, `message`, `details`.
- Status codes: 400 validation, 401, 403, 404, 409, 413, 429, 500.
- No stack traces in responses.
- Full route list is in section 11 and mirrored by OpenAPI.

## 6. Repository structure

- `backend/app/main.py`: app factory, middleware
- `backend/app/api/v1/`: routers (auth, ingest, pipeline, complaints, clusters, interventions, alerts, geo, metrics, audit)
- `backend/app/services/`: ingest, redaction, language, embedding, clustering, signals, rootcause, interventions, audit
- `backend/app/llm/`: adapter interface, gemini client, rule-based client
- `backend/app/models/`: ORM models and Pydantic schemas
- `backend/app/core/`: config, security, logging, dependencies
- `backend/alembic/`: migrations
- `backend/tests/`: unit, integration, fixtures
- `frontend/src/pages/`, `components/`, `api/`, `i18n/`, `tests/`
- `data/`: synthetic generator, sample CSV, held-out labels
- `docs/`: documents 02 to 13
- `docker-compose.yml`, `.env.example`, `README.md`, `AGENTS.md`

## 7. Configuration
All settings come from environment variables through one typed config object: database URL, JWT secret and expiry, Gemini key, LLM model name and timeout, low-confidence threshold, intervention window weeks, allowed origins, upload limits, repeat window, location dominance threshold, embedding model name and cache directory, cluster distance threshold, random seed, thresholds. No secrets in the repo. `.env.example` lists names only.

## 8. Error handling and logging
- Central exception handlers map errors to the standard body.
- Structured logs with request IDs.
- Logs must never contain complaint text or secrets.
- Pipeline runs record start, end, row counts and any fallback used.

## 9. Scalability path (stated, not built)
SQLite to Postgres; in-process pipeline to a background worker queue; embedding cache to a vector index such as pgvector; add read replicas for dashboards. We describe this honestly as future work.

## 10. Key decisions
- **Block-wise clustering:** compare only within department and category to cut comparisons and improve precision.
- **Adapter for the LLM:** the product still works without any external model.
- **Redaction before storage:** raw PII never reaches the database or a model.
- **Hybrid root cause:** numbers from code, wording from the model, both validated.

## 11. Route list
Prefix `/api/v1`. Officer rows are scoped by district, supervisor rows by department.

| Method and path | Roles | Purpose |
|---|---|---|
| GET `/health` | public | Status (no prefix) |
| POST `/auth/login` | public | Token |
| GET `/auth/me` | any | Current user and scope |
| POST `/ingest/upload` | supervisor | Validate and store CSV |
| POST `/pipeline/run` | supervisor | Run pipeline |
| GET `/pipeline/runs` | supervisor, admin | Run records |
| GET `/complaints` | officer, supervisor, admin | Paginated, scoped |
| GET `/clusters` | officer, supervisor, admin | Filters, sort, pagination |
| GET `/clusters/{id}` | officer, supervisor, admin | Detail and signals |
| GET `/clusters/{id}/evidence` | officer, supervisor, admin | Cited complaints |
| GET `/clusters/{id}/suggested-actions` | officer, supervisor | Templates for the root cause |
| POST `/clusters/{id}/reviews` | officer, supervisor | Accept, edit, reject |
| POST `/interventions` | officer, supervisor | Create as `proposed` |
| GET `/interventions` | officer, supervisor, admin | Board data |
| PATCH `/interventions/{id}/status` | officer, supervisor | Valid transitions only |
| GET `/alerts` | officer, supervisor, admin | List |
| POST `/alerts/{id}/acknowledge` | officer, supervisor | Mark seen |
| GET `/geo/repeat-intensity` | officer, supervisor, admin | Repeat rate and count per area, grid and table |
| GET `/metrics` | officer, supervisor, admin | Five measures |
| GET `/audit` | admin | Read-only |

Assumptions: admin is read-only everywhere except user management. Moving an
intervention from `proposed` to `accepted` needs a supervisor (doc 03). User
management is done by the seed script in the demo, with no user routes.
Out-of-scope or unknown cluster IDs return 404 (not 403) on cluster read and
review routes. For officers, cluster scoping uses `EXISTS` on `Complaint.district`
(so ward/block clusters with null `clusters.district` remain visible), and
evidence and timeline points are filtered to the officer's district. Known limit:
cluster-level aggregates (`size`, `repeat_rate`, etc.) reflect all complaints in
the cluster across districts, while complaint text and timeline points from
other districts stay hidden.
- `GET /clusters/{id}/suggested-actions` returns the effective root-cause code (`edited_code` if latest review is `edited`, `OTHER_UNCLEAR` if `rejected`, else AI hypothesis), `cause_origin`, and static templates (403 for admin, 404 out of scope).
- `PATCH /interventions/{id}/status` enforces conditional status transitions (`UPDATE ... WHERE status = <expected>`), returning 400 `INVALID_TRANSITION`, 403 for disallowed roles, 404 out of scope, and 409 `STATUS_CHANGED` on concurrent modification. `POST /pipeline/run` continues to return 409 when protected clusters exist.
- **Map deviation (Phase 8.4):** No Leaflet or external map library is used because ward codes are fictional and no real geographic coordinates exist (docs 06, 08, 13). `GET /geo/repeat-intensity` returns `(district, block, ward)` complaint counts and repeat rates, rendered as a shaded grid and identical data table.
- **Supervisor scope limitation (Phase 8):** The `users` table has no `department` field (only `department_scope`, unused by alert/metrics/geo queries), so supervisors currently see all districts and departments on `/alerts`, `/metrics`, and `/geo/repeat-intensity`.

