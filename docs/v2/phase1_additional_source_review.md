# Nivara V2 — Phase 1B/1C Additional Source Review

Branch: dev/nivara-v2-audit

## Scope access: cluster detail and evidence
- Cluster detail/evidence endpoints call _get_scoped_cluster_row, which applies officer district membership or supervisor department membership before exposing cluster information.
- Officer evidence and timeline records are additionally filtered by district.
- Supervisor/admin evidence retrieval is based on the scoped cluster's evidence_ids and Complaint.cluster_id; review integrity should verify that evidence_ids are consistent with the cluster and database records.
- Review notes are redacted before persistence, and audit snapshots exclude free-text notes.

## Intervention lifecycle source review
- Intervention list applies the same cluster scope filter.
- Status transition lookup also applies scope before returning the record, yielding not-found for out-of-scope records.
- Transitions are constrained by an explicit state/role mapping and concurrency update guard.
- Status completion measurement uses complaint timestamps as the post-window data boundary; validate the measurement semantics with targeted tests, particularly how future observation windows are represented and when data is considered sufficient.
- Creation redacts PII from action and owner text and validates cluster scope/template compatibility.

## Ingestion source review
- Supervisor role is required at route level.
- Department scope is passed to ingest service and row validation rejects complaints whose department differs from the scoped department.
- UTF-8 BOM handling, required column validation, row count cap, upload size cap, PII redaction, HMAC reference hashing, and duplicate detection are present.
- Upload reads chunks but accumulates them in memory, bounded by MAX_UPLOAD_MB. Current behavior appears bounded; consider a spooled temporary file only if larger upload limits are introduced.
- Row errors use column/reason codes rather than echoing complaint text.
- Audit records include hashed file/reference identifiers and summary counts, not raw text.

## Test verification limitation
GitHub Actions dispatch isn't available through the current connected GitHub tool surface. The dedicated manual workflow was committed but cannot be triggered or observed here. These are static source-review findings only.

## Remaining verification
- Test alert and metric scope changes in CI.
- Add/check supervisor and officer evidence-isolation regression tests.
- Exercise intervention transition permissions and measurement logic.
- Exercise malformed/oversized CSV, duplicates, redaction, and department-scope rejection.
- Confirm audit log snapshots and error/log paths remain text-free.
