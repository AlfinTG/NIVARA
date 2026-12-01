# Nivara V2 — Initial Audit

Date: 2026-12-01
Branch: dev/nivara-v2-audit
Scope: Initial repository/code review and previously verified production data observations. This is not a fresh full runtime test.

## Verified project foundation
- React/Vite/TypeScript frontend and FastAPI/Python backend.
- SQLAlchemy and PostgreSQL-compatible persistence.
- JWT auth; login rate limiter in backend auth route.
- Block-wise agglomerative clustering by department/category.
- Root-cause orchestration with rules, optional Gemini adapter, validation, and fallback.
- Synthetic-data notice and fictional geography disclosures in README/UI.
- Audit logging, alerts, intervention tracking, and metrics modules.

## Initial concerns / workstreams
1. **Clustering and root-cause quality:** Prior deployed pipeline run used TF-IDF and rules fallback, not multilingual E5 or Gemini. Previous audit found 250/498 clusters categorized OTHER_UNCLEAR, with average confidence 0.20. This is a major quality improvement candidate; avoid presenting these hypotheses as verified causes.
2. **Data coverage/integrity:** Prior SQL checks found 16,000 complaints and 498 clusters, with 15,654 complaints represented by summed cluster sizes. Investigate the 346 difference without assuming it is an error; establish explicit cluster coverage metrics.
3. **Interventions/outcome loop:** Prior database verification showed zero interventions. The prevention/measurement loop needs functional and demo-data verification.
4. **Alerts:** Alert generation, duplicate handling, acknowledgement behavior, severity distribution, and role-specific access should be audited.
5. **Frontend mobile usability:** Screenshots showed long/tall tables and tabs on a mobile viewport. Verify layout, overflow, controls, navigation, accessibility, and interaction on narrow screens.
6. **API/schema drift:** The frontend API client uses hand-maintained TypeScript types mirroring backend schemas. Review compatibility and error handling.
7. **Security/access scope:** Verify role permissions, department/district scope, data isolation, audit safety, upload validation/redaction, and secrets/configuration.
8. **Synthetic map semantics:** The map is schematic and fictional; ensure labels and metrics are not presented as real geographic evidence.
9. **Documentation/deployment drift:** README still has placeholder Cloud Run URLs; reconcile documented deployment/configuration with actual Vercel/Render/Neon deployment setup after verification.
10. **Tests and CI:** Review current workflows and quality checks; run or trigger supported CI tests before changing production behavior.

## Safe development rules
- Do not commit directly to main.
- One focused issue per feature branch/commit.
- Review diffs and tests before merge.
- Do not rerun database seed or pipeline against production without a justified, reviewed plan.
- Synthetic data only for demo; no real citizen PII.
- Root causes remain hypotheses, not conclusions.

## Suggested audit order
A. API/auth and role isolation
B. Pipeline/clustering quality and coverage
C. Alerts
D. Interventions and outcome measurement
E. Metrics/dashboard semantics
F. Mobile UI/accessibility
G. Deployment, configuration, documentation and CI
