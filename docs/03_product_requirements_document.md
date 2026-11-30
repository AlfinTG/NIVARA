# 03 Product Requirements Document (PRD)

*Nivara v1 (hackathon build)*

## 1. Purpose
Nivara helps department officers reduce repeat grievances by finding recurring patterns, proposing root causes, recommending preventive actions and tracking whether they worked.

## 2. Users

| Role | Needs | Access |
|---|---|---|
| District Officer | See what to fix first in my district; review suggestions; create actions | Own district data |
| Department Supervisor | Cross-district view; run the pipeline; approve interventions | Own department, all districts |
| Admin / Auditor | Manage users; inspect audit log; no editing of cases | All, read-focused |

## 3. User stories
- As an officer, I want repeat-complaint clusters ranked by impact so I know what to fix first.
- As an officer, I want to see the complaints behind each root-cause suggestion so I can trust or reject it.
- As an officer, I want suggested preventive actions so I do not start from a blank page.
- As a supervisor, I want to see whether completed actions reduced repeats.
- As an auditor, I want every AI output and decision logged so I can review them.

## 4. Functional requirements with priority and acceptance criteria

P0 = must ship, P1 = should ship, P2 = nice to have.

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| FR-1 | Upload complaint CSV | P0 | Valid CSV is accepted; invalid columns, wrong types and files over the size limit are rejected with a clear error report |
| FR-2 | Redact PII, tag language | P0 | Test phone numbers, ID numbers and emails never appear in stored text; language tag is set for every row |
| FR-3 | Group similar complaints | P0 | Planted duplicate groups in test data land in one cluster; unrelated complaints do not |
| FR-4 | Repeat and quality signals | P0 | Repeat rate, reopen rate and fast-close-return match hand-computed values on a small fixture |
| FR-5 | Root-cause hypothesis | P0 | Every cluster has a code from the taxonomy and a confidence; invalid model output falls back to rules |
| FR-6 | Explainable summary | P0 | Summary cites complaint IDs that exist in the cluster; the UI shows those complaints |
| FR-7 | Intervention tracker | P0 | Officer can create, assign, update status; baseline and post repeat rates are stored |
| FR-8 | Trend alerts | P1 | A planted spike produces an alert; normal weeks do not |
| FR-9 | Ward/block map | P1 | Tile map shows repeat intensity; same data is available as a table |
| FR-10 | Officer review | P0 | Accept, edit or reject is stored with a note and timestamp |
| FR-11 | Metrics page | P1 | Five success measures displayed with how each is computed |
| FR-12 | Audit log | P1 | AI outputs, reviews and intervention changes appear in the log with actor and time |
| FR-13 | Auth and roles | P0 | Unauthenticated calls get 401; wrong role gets 403; district scoping (officer) and department scoping (supervisor) enforced |
| FR-14 | Hindi/English UI toggle | P2 | UI labels switch; page language attribute updates |
| FR-15 | Export cluster report | P2 | Download a cluster summary with evidence IDs as CSV or PDF |

## 5. Non-functional requirements
- **Security and privacy:** see document 08.
- **Performance:** pipeline on about 10,000 complaints completes in a few minutes on a laptop; dashboard pages load within a couple of seconds on demo data. These are targets to measure, not guarantees.
- **Accessibility:** WCAG AA-minded; keyboard operable; data-table alternatives for charts and map.
- **Reliability:** demo works offline using rule-based fallback and precomputed embeddings.
- **Maintainability:** typed, linted, tested, layered.

## 6. Out of scope
Speech-to-text, live integration with state systems, person-level scoring, automated closure or escalation, mobile apps.

## 7. Release plan
- **Release A (MVP):** FR-1 to FR-7, FR-10, FR-13.
- **Release B:** FR-8, FR-9, FR-11, FR-12.
- **Release C:** FR-14, FR-15 and polish.

## 8. Product success measures
Classification F1, root-cause review acceptance rate, repeat complaint rate, time to identify an emerging issue, action closure rate. See document 02 for definitions. All values shown in the demo come from synthetic data and are labeled so.

## 9. Dependencies and risks
- Embedding model download or memory limits on free hosting. Mitigation: precompute embeddings, TF-IDF fallback.
- LLM API outage or quota. Mitigation: rule-based fallback behind the same interface.
- Scope creep. Mitigation: stop after Release A if time is short.
