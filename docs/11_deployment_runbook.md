# 11 Deployment Runbook

*Nivara: deployment, configuration, smoke testing and rollback*

Hosting plans, free-tier limits and CLI commands change often. Check each provider's current documentation before relying on any detail here. Nothing in this runbook counts as done until it has been run.

## 1. Deployment targets

| Part | Recommended | Notes |
|---|---|---|
| Frontend | Google Cloud Run (`frontend/Dockerfile`, nginx on port `8080`) | Build with `VITE_API_BASE_URL` set to the backend Cloud Run URL |
| Backend | Google Cloud Run (`backend/Dockerfile`, uvicorn on `0.0.0.0:$PORT`) | Non-root user; secrets mounted via Google Secret Manager |
| Database | Neon Postgres (`sslmode=require`) | Serverless Postgres; preserves data across Cloud Run scale-to-zero |
| Local and fallback | `docker-compose` on your laptop | Runs Postgres 16 + backend + frontend locally |

**Decision:** deploy backend and frontend as separate Cloud Run services backed by Neon Postgres and Google Secret Manager, and keep `docker-compose.yml` for local full-stack parity.

## 2. Important constraints
- **Memory:** an embedding model may not fit small free instances. Plan: precompute embeddings and cluster results for the seed data, and run the live pipeline only on small uploads. Keep the TF-IDF fallback enabled so the app never fails on model load.
- **Cold starts:** free instances may sleep. Open the app a few minutes before the demo.
- **Secrets:** set through the provider's environment settings, never in the repository.

## 3. Configuration

| Variable | Purpose | Example or note |
|---|---|---|
| DATABASE_URL | Database connection | Neon Postgres URL with `?sslmode=require` |
| JWT_SECRET | Token signing | Long random value |
| JWT_EXPIRE_MINUTES | Token lifetime | Short, for example 60 |
| GEMINI_API_KEY | LLM access | Optional; fallback if absent |
| LLM_ENABLED | Switch for the model | true or false |
| LLM_MODEL_NAME | Gemini model ID | Default `gemini-2.5-flash` |
| LLM_TIMEOUT_SECONDS | Timeout per LLM request | Default 20 |
| LOW_CONFIDENCE_THRESHOLD | Threshold below which root cause is flagged weak | Default 0.5 |
| INTERVENTION_WINDOW_WEEKS | Equal window before/after intervention date D | Default 8 |
| ALLOWED_ORIGINS | CORS | The frontend URL only |
| MAX_UPLOAD_MB, MAX_ROWS, MAX_TEXT_LENGTH | Upload and text length limits | Set conservatively (default max text 5000) |
| REPEAT_WINDOW_DAYS | Recurrence window | Default 30 |
| LOCATION_DOMINANCE_THRESHOLD | Share of complaints needed to locate a cluster at ward or block | Default 0.6 |
| EMBEDDING_MODEL_NAME | Sentence-transformers model ID | Default `intfloat/multilingual-e5-small` |
| EMBEDDING_CACHE_DIR | Directory for on-disk embedding vector cache | Default `.embedding_cache` |
| CLUSTER_DISTANCE_THRESHOLD | Cosine distance threshold for agglomerative clustering | Default 0.35 (tuned on train split) |
| RANDOM_SEED | Seed for deterministic evaluation and pipeline runs | Default 42 |
| SALT_SECRET | Hashing source references | Long random value |
| VITE_API_BASE_URL | Frontend build variable | Backend URL |
| VITE_SHOW_DEMO_ACCOUNTS | Show reviewer demo accounts panel on sign-in | `true` or `false` (default off) |
| VITE_DEMO_PASSWORD | Demo password displayed/filled in the sign-in panel | Synthetic demo only; rotate after judging |
| DEMO_USER_PASSWORD | Initial password for demo accounts in seed script | Development / demo only |

`.env.example` lists every name with no values.

## 4. Pre-deployment checklist
- All tests pass locally (real run, recorded).
- Lint is clean; audits reviewed.
- No secrets in the repository history.
- Migrations apply cleanly on an empty database.
- Seed script works.
- Docker image builds and runs locally.

## 5. Local run with docker-compose
1. Copy `.env.example` to `.env` and fill values.
2. Build and start the services.
3. Run migrations.
4. Run the seed script to create users, taxonomy, and sample data.
5. Open the frontend and sign in with a seeded account.

## 6. Production deployment steps (Google Cloud Run + Secret Manager + Neon)
1. Create a Neon Postgres database and copy its connection string (with `?sslmode=require`).
2. Store secrets (`DATABASE_URL`, `JWT_SECRET`, `SALT_SECRET`, and optionally `GEMINI_API_KEY` and `DEMO_USER_PASSWORD`) in **Google Secret Manager**.
3. Build and deploy the **backend** Cloud Run service from `backend/Dockerfile`, binding `0.0.0.0:$PORT` (default `8080`), mounting the Secret Manager secrets as environment variables, and configuring the startup/health probe on `/health`.
4. Run Alembic migrations against Neon once from a machine/job with the `DATABASE_URL` secret:
   ```powershell
   backend\.venv\Scripts\alembic.exe -c backend\alembic.ini upgrade head
   ```
5. Run the seed script once against Neon to load reference data, demo users, synthetic CSV, precomputed clusters, and the demo intervention:
   ```powershell
   backend\.venv\Scripts\python.exe backend\scripts\seed.py --load-sample --run-pipeline --demo-intervention
   ```
6. Build and deploy the **frontend** Cloud Run service from `frontend/Dockerfile` with `--build-arg VITE_API_BASE_URL=<BACKEND_CLOUD_RUN_URL>` (nginx listens on port `8080` with `try_files` SPA fallback).
7. Update `ALLOWED_ORIGINS` on the backend Cloud Run service to `<FRONTEND_CLOUD_RUN_URL>` and redeploy/update revision.
8. Run the smoke tests below.
9. Record the deployed URLs and the commit hash used.

## 7. Smoke tests (run after every deploy)

| Check | Expected |
|---|---|
| GET /health | 200 and a simple status body |
| Sign in as each role | Token returned; wrong password rejected |
| Overview page loads | Seeded clusters visible |
| Open a cluster | Evidence complaints and summary visible |
| Upload a tiny valid CSV | Accepted with a row report |
| Upload an invalid file | Rejected with a clear message |
| Run pipeline on the tiny file | Completes; fallback noted if used |
| Create and complete an intervention | Before and after values saved |
| Audit page as admin | Entries visible |
| Officer opens an admin route | 403 |
| Keyboard-only pass on one flow | Operable end to end |

## 8. Rollback
- Keep the previous deployment and its commit hash.
- Backend: redeploy the previous image or revert the commit; the provider's rollback feature can be used if available.
- Frontend: promote the previous build.
- Database: take a backup before running migrations; write reversible migrations; if a migration fails, restore the backup or run the down migration.
- After rollback, rerun the smoke tests.

## 9. Operations basics
- Check logs for repeated errors and for any complaint text (there must be none).
- Rotate secrets if exposed: change the value, redeploy, confirm old tokens fail.
- Reset the demo: run the seed script's reset option to restore known data.

## 10. Troubleshooting
- **CORS error in the browser:** `ALLOWED_ORIGINS` does not match the frontend URL.
- **Backend crashes on start:** missing environment variable or failed model load; check logs and confirm the fallback setting.
- **Pipeline times out:** reduce upload size or use cached results.
- **Data disappears after restart:** the database is on an ephemeral disk; move to Postgres.
- **Hindi text shows boxes:** add a font that supports Devanagari to the font stack.
