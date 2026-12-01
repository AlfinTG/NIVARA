# Phase 1 Consolidated Security & Reliability Gate

Branch: dev/nivara-v2-audit

## Implemented on this branch
- Alert listing and acknowledgement department scope for supervisors; officer district scope preserved.
- Metrics service receives the authenticated user and scopes complaint/cluster operational metrics by district/department; system-wide synthetic classification evaluation remains clearly labeled.
- Officer cluster-linked metric scoping resolves district through associated Complaint records, including ward clusters with null Cluster.district.
- Metrics scope failures now use 403 AppError paths rather than uncaught ValueError.
- Regression tests added for alert cross-department list/acknowledgement, metrics district/department isolation, upload size, invalid encoding and duplicate ingestion.
- CI workflow includes backend tests and Ruff plus frontend tests, ESLint and production build; push and pull-request path triggers include backend, frontend and workflow changes.

## Source review
- Authentication and role checks appear present; generic auth failures, inactive account check, and login limiter were observed.
- Cluster evidence and timeline scope reviewed; existing tests cover district isolation and text exclusion.
- Intervention service scope, role/state transition mapping, concurrency guard, PII redaction and audit snapshot behavior reviewed; existing integration tests cover lifecycle and conflict behavior.
- CSV upload source review found extension/content checks, bounded size/row count, required columns, redaction, duplicate detection, HMAC reference hashing and text-free audit/error outputs.

## Not verified
- Earlier Phase 1 CI run passed. The latest main commits (geo department scope, regression test, and expanded CI) have not yet completed a fresh CI run.
- This is not a penetration test or security certification.
- Live production database and deployments were not changed.
- Supervisor department scoping depends on department_scope correctly configured for users and department_id populated on clusters.
- Metrics classification agreement is system-wide synthetic and should not be mistaken for scoped operational data.
- Evidence consistency, upload memory behavior, measurement semantics and log safety should be validated in test execution.

## Required verification
Run CI on main for the latest commits. Inspect all failures. Do not use production Neon for tests. Only after passing CI should the branch be considered ready for review.
