# Nivara V2 — Phase 1: Security and Reliability Audit Plan

Branch: dev/nivara-v2-audit
Status: PLANNED — findings must be verified against runtime tests before fixes.

## Scope
- Verify role-based access enforcement on every API route, including department/district scoping.
- Verify auth/session error semantics and token expiry handling.
- Review upload validation, size limits, PII redaction, logging, and audit records.
- Verify API response errors are consistent and frontend handles transient failures without falsely logging out users.
- Review configuration defaults and deployment environment assumptions.

## Test cases to implement or confirm
1. Unauthenticated API requests return 401.
2. Authenticated user with disallowed role returns 403.
3. District/department scope cannot be bypassed by altering IDs or query filters.
4. Inactive users cannot authenticate or continue using protected endpoints.
5. Login rate limiting is enforced and doesn't expose account-existence signals.
6. Upload content/type/size validation is enforced; malformed CSVs fail safely.
7. PII redaction is applied before persisted complaint text and model calls.
8. Logs and audit records do not expose complaint text, secrets, or tokens.
9. Frontend distinguishes unauthorized (401) from temporary network/server failures.
10. Tests run without connecting to production Neon or mutating production data.

## Gate
No production data changes. No deployment changes. No edits or commits to main. Only work on dev/nivara-v2-audit.
