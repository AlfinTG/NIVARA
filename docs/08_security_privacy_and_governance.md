# 08 Security, Privacy & Governance

*Nivara: threat model, privacy controls, human oversight and security practices*

This document describes design intent for a hackathon build. It is not legal advice. A real deployment would need review by the department's legal and security teams, including alignment with applicable Indian data protection law (for example the Digital Personal Data Protection Act, 2023). Verify current requirements before any pilot.

## 1. Guardrails from the brief
- No automated adverse action against complainants or officers.
- Protect identities.
- Redact sensitive text.
- Audit model outputs.

Every control below traces to one of these.

## 2. Assets and data classification

| Asset | Sensitivity | Handling |
|---|---|---|
| Raw complaint text | High (may contain PII) | Redacted on entry; raw text never stored |
| Redacted complaint text | Medium | Stored; access by role and district |
| Credentials, JWT secret, API keys | Critical | Environment variables only |
| Cluster summaries and metrics | Medium | Role-based access |
| Audit log | High integrity | Append-only |

## 3. Threat model (STRIDE-style)

| Threat | Example | Mitigation |
|---|---|---|
| Spoofing | Stolen or guessed login | Hashed passwords, JWT expiry, login rate limit, generic errors |
| Tampering | Edited audit rows or poisoned upload | Append-only audit, strict upload validation, schema checks |
| Repudiation | Officer denies a decision | Audit log with actor and time |
| Information disclosure | PII leaks via text, logs or LLM | Redaction before storage and before any model call, no complaint text in logs, district scoping |
| Denial of service | Huge file or request flood | Size and row limits, rate limiting, pagination caps |
| Elevation of privilege | Officer calls admin route | Role checks on every route, tests for 403 |
| Prompt injection | Complaint says: ignore your rules | Complaint text treated as data, schema-validated output, no tool access for the model |
| Supply chain | Malicious package | Pinned versions, minimal dependencies, vulnerability scan |
| Misuse of outputs | Cluster used to blame a person | No person-level scoring, advisory labels, governance rules below |

## 4. Privacy controls
- **Minimization:** only fields needed for analysis are accepted; extra columns are dropped.
- **Redaction:** phone numbers, ID-like numbers, emails and name cues are replaced with tokens before storage. Redaction is imperfect, especially for names in free text. The UI and documents say so.
- **Pseudonymization:** source references are stored as salted hashes.
- **Aggregation:** location is kept at ward or block level; no precise coordinates.
- **Model calls:** only redacted text is sent to any external model. If a deployment cannot send data externally, the rule-based adapter runs alone.
- **Retention:** demo data is synthetic and resettable; a pilot would set retention with the department.
- **Access:** officers see their district; supervisors their department; admins see audit and users.
- **Demo sign-in panel:** demo credentials are shown on the sign-in screen only when `VITE_SHOW_DEMO_ACCOUNTS` is `"true"`, are for synthetic demo data only, and must be rotated after judging.

## 5. Human oversight
- Every root-cause output is a **hypothesis** that an officer can accept, edit or reject.
- No action runs without a human creating or approving it.
- Low-confidence results are labeled and need review.
- Officer decisions are logged and shown as acceptance-rate metrics.
- A shadow-mode pilot compares Nivara's suggestions with officers' own judgment before any reliance.

## 6. AI governance
- Documented model boundaries (document 05).
- Fixed taxonomy; no free-form labels.
- Evidence IDs required for every explanation.
- Fallback to rules when output is invalid.
- Audit record per AI output: input hash, output, version, and whether the fallback was used.
- Periodic review of rejected suggestions to find systematic errors.
- **Fairness check:** show rates, not only counts, so high-volume areas are not unfairly highlighted; review whether suggestions differ systematically by district or language.

## 7. Secure development practices
- Secrets only in environment variables; `.env.example` has names only; `.env` is git-ignored; a secret scanner runs before commits.
- Pydantic validation for every input; parameterized queries through the ORM.
- Passwords hashed with bcrypt; JWT with short expiry and a strong secret.
- CORS limited to the known frontend origin; secure headers set.
- File upload: type check, size cap, row cap, safe CSV parsing, no execution of uploaded content.
- Rate limits on login and upload.
- Errors return generic messages; details go to logs without complaint text.
- Dependency pinning and a vulnerability scan (for example pip-audit and npm audit) with results reported honestly.
- Principle of least privilege for any database user and API key.

## 8. Governance rules for the team and the product
1. Nivara is advisory. It must not be wired to any action that affects a person.
2. No officer or citizen scoring, ranking or flagging.
3. Documentation must match implementation: no claim of a control that is not built and tested.
4. Synthetic data is labeled everywhere it appears.
5. Any real data use requires the department's approval and a data sharing agreement outside this project.

## 9. Incident basics (for the runbook)
If a secret leaks: rotate it, redeploy, review logs. If PII is found in stored text: purge affected rows, patch the redaction rule, add a regression test.

## 10. Verification mapping
Each control above has a test or a manual check in document 09, for example redaction tests, 401 and 403 tests, upload limit tests, and a prompt-injection test case.
