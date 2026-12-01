# Nivara V2 — Regression Coverage Inventory

Branch: dev/nivara-v2-audit

## Evidence isolation
Existing test_clusters_api.py includes test_cluster_detail_and_evidence_scoping_and_404. It checks cross-scope cluster 404 behavior, multi-district cluster evidence counts, district-specific evidence item filtering, and exclusion of the other district's complaint text from detail/timeline payloads.

## Intervention lifecycle
Existing test_interventions_api.py covers:
- Authentication requirements.
- Past due-date rejection.
- Cluster scope rejection on create.
- PII redaction from action text and log capture.
- Baseline calculation and measurement note.
- Role transition restrictions (officer acceptance prohibited; supervisor acceptance allowed; officer progresses accepted -> in_progress -> done).
- Invalid transitions and terminal-state enforcement.
- Audit snapshots omit action_text.
- Pipeline conflict after intervention exists.
- Optimistic transition race returning 409.

## Ingestion coverage additions on this branch
New tests added for:
- Upload size rejection.
- Invalid UTF-8 rejection.
- Duplicate file upload behavior.

Existing tests in the ingestion suite should be reviewed/run to confirm department mismatch validation, required columns, and PII redaction paths.

## Verification status
These test cases have been inspected statically; the suite has not yet been executed. A dedicated manual GitHub Actions workflow exists on this branch, but execution is not confirmed.

## Suggested execution gate
Run in backend environment:
```bash
uv sync --group dev
uv run pytest -q
uv run ruff check app tests
```

Do not point this run at production Neon. Test fixtures should use the isolated test DB configured in conftest.py.

## Scope
This document is a test-source inventory, not a test pass report or security certification.
