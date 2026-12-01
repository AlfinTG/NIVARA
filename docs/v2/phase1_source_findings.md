# Nivara V2 — Phase 1 Audit Findings (Source Review)

Branch: dev/nivara-v2-audit
Reviewed source paths on this branch: auth.py, dependencies.py, alerts.py, clusters.py, interventions.py, metrics.py, ingest.py.

## High priority: Metrics are not role-scoped
`compute_metrics(db)` builds global counts for reviews, complaints, interventions, and cluster-alert timing. The API requires a valid role, but does not pass the user to the metrics service. This means officer/supervisor metric views may receive repository-wide aggregates rather than aggregates scoped to their district/department. Confirm product intent and test this behavior. Recommended remediation: implement role-scoped metrics with the same scope semantics used in clusters, or explicitly label metrics as system-wide and restrict visibility appropriately.

## High priority: Supervisor alert scope is global
`alert_queries._alert_in_scope()` explicitly returns the unfiltered query for supervisors because department scope is not implemented there. Acknowledge also does not apply a supervisor department scope. This is documented as a limitation, but remains a privacy/isolation gap if the data is not strictly demo-only. Recommended remediation: add a department scope field/relationship and scope alert list, count, and acknowledge consistently; or disable supervisor alert access until implemented.

## Positive controls observed
- Login returns generic failure messages for unknown, incorrect-password, and inactive-account cases.
- Login rate limiter is called per IP/email key.
- Protected API user resolution validates JWT subject UUID, account existence, and active status.
- Role checks return 403 when role is not allowed.
- Cluster list/detail/evidence paths use officer district or supervisor department scope helpers.
- CSV upload checks extension/content type and streams with an upload size cap; supervisor-only role.
- Intervention creation validates scoped cluster access and redacts PII from action/owner text.

## Important test/review items still open
- Supervisor department scope should be tested in all alert actions and metrics.
- Metrics may need district/department filters or explicit system-wide designation.
- Check cluster detail's evidence_total/evidence_visible semantics for supervisors and admins.
- Review intervention status transitions and measurement calculations for authorization and scope consistency.
- Test file close/cleanup and memory behavior for oversized upload rejection.
- Run automated tests in a safe isolated environment; no production database.

## Safety
This is source review, not runtime verification. No production data touched. No deployment changes. No edits to main.
