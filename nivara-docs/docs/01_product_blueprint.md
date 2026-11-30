# Nivara — Product Blueprint

**Product:** Nivara  
**Mission:** Fix the cause, not just the complaint.  
**Product category:** Grievance Root-Cause Intelligence and Repeat-Complaint Prevention  
**Status:** Hackathon MVP blueprint  
**Operating principle:** Detect → Explain → Prevent → Measure

This blueprint is the master product-alignment document for the Nivara build. It translates the project documentation into a visual architecture, end-to-end journey, MVP boundaries, and evaluation map. Detailed requirements and implementation constraints remain in documents 02–13.

---

## 1. Problem and value proposition

Grievance systems can process complaints individually without surfacing the recurring service-delivery problem behind them. Nivara adds an analytical layer that identifies repeated complaint patterns, assembles supporting evidence, suggests root-cause hypotheses and preventive actions, and measures recurrence after an intervention.

**Value proposition:** Help government officers move from repeatedly processing complaints to identifying and preventing recurring service failures.

Nivara is not a replacement for CM Helpline 181 or other grievance channels. It is not a complaint-registration portal, chatbot, ticket-closing engine, citizen/officer scoring system, autonomous escalation mechanism, or decision-maker.

## 2. Target users and decisions

| User | Primary need | Nivara-supported decision |
|---|---|---|
| District Officer | Prioritize recurring service problems | Which problem deserves attention first? |
| Department Supervisor | Understand evidence and review hypotheses | What may be causing this pattern, and what should be checked? |
| Admin / Auditor | Ensure traceability, access control, and integrity | Who uploaded, reviewed, changed, or acted on this analysis? |

Nivara provides decision support. Officers remain accountable for reviewing hypotheses and selecting actions.

## 3. Core product loop

`DETECT → EXPLAIN → PREVENT → MEASURE`

1. **Detect:** Ingest and validate complaint records; identify similar complaints and recurrence signals.
2. **Explain:** Assemble evidence and generate structured, reviewable root-cause hypotheses.
3. **Prevent:** Let authorized officers review and create preventive interventions from editable templates.
4. **Measure:** Track repeat-complaint indicators before and after the intervention without claiming causal proof.

## 4. Visual system architecture

```mermaid
flowchart TD
    A[CSV complaint data] --> B[Upload & validation]
    B --> C[PII redaction and language tagging]
    C --> D[Storage and run metadata]
    D --> E[Embedding service]
    E --> F[Similarity and clustering]
    F --> G[Deterministic recurrence signals]
    G --> H[Root-cause engine]
    H --> I[Evidence and structured hypothesis]
    I --> J[Officer review]
    J --> K[Preventive intervention]
    K --> L[Intervention tracking]
    L --> M[Before / after measurement]
    D --> N[Dashboard and audit history]
    F --> N
    G --> N
    I --> N
    L --> N
    M --> N
```

### Technology choices

- **Frontend:** React, Vite, TypeScript
- **Backend:** Python, FastAPI, Pydantic
- **Database:** SQLite for simple local MVP or PostgreSQL where deployment requires it
- **Embeddings:** Multilingual Sentence Transformer (E5-small-class)
- **Similarity and clustering:** Cosine similarity and scikit-learn clustering
- **LLM hypothesis support:** Gemini behind a constrained adapter; optional, never required for core pipeline execution
- **Testing:** pytest, Vitest, Ruff, ESLint
- **Deployment:** Docker and the deployment runbook
- **Architecture style:** Modular monolith; do not introduce microservices for the hackathon MVP

### Processing boundaries

- Deterministic Python code handles validation, redaction, calculations, signal generation, schema validation, and fallbacks.
- Embeddings and clustering support pattern discovery, not proof of causation.
- Gemini receives only appropriately redacted, limited evidence and calculated signals; it returns constrained structured hypotheses.
- Model output must be validated against the taxonomy, bounds, evidence membership, and output-length constraints.
- The system must remain usable with the LLM disabled, using rules/fallback output.

## 5. End-to-end user journey

### Journey A — Analyze a complaint dataset
1. User signs in with the permitted role.
2. User uploads a CSV on **Upload & Run**.
3. System validates columns, data types, required fields, row-level errors, and upload limits.
4. System redacts PII before any external model call and records dataset/run metadata.
5. User starts analysis and sees processing status.

### Journey B — Discover a recurring issue
6. Analysis generates embeddings, similarity results, and complaint clusters.
7. Deterministic signals calculate recurrence, reopen patterns, fast-close-return, SLA gaps, and trend spikes where data supports them.
8. Overview presents a ranked **Fix-first queue**.
9. User opens a cluster to inspect its complaint evidence, trend, locations, and indicators.

### Journey C — Review the explanation
10. Root-cause engine generates a hypothesis with a taxonomy label, summary, confidence (as a model/rule indicator—not a calibrated probability unless calibrated), and evidence references.
11. Officer accepts, edits, or rejects the hypothesis. Review decisions are logged.
12. UI clearly distinguishes observed evidence, calculated signals, and AI-generated interpretation.

### Journey D — Prevent and measure
13. Officer selects or edits a preventive-action template and creates an intervention.
14. Intervention tracks responsible office/role, due date, description, and state.
15. Intervention transitions through **Proposed → Accepted → In progress → Done**.
16. Dashboard compares repeat-complaint indicators before and after intervention and communicates limitations.

## 6. MVP scope and priorities

### P0 — Must ship: end-to-end core
- Authentication and role/district access checks appropriate to the demo.
- CSV upload, validation, error reporting, and safe redaction.
- Dataset/run status and persistence.
- Multilingual complaint embeddings with cache and TF-IDF fallback.
- Similarity and clustering.
- Recurrence, reopen, fast-close-return, and trend signals supported by available data.
- Cluster list and cluster evidence detail.
- Structured root-cause hypothesis with rules fallback and validation.
- Human review: accept, edit, reject.
- Intervention creation, state tracking, and before/after measurement.
- Audit trail for key uploads, analysis runs, review, and intervention changes.
- Synthetic seed data and reproducible demo path.

**MVP completion criterion:** a user can run the seeded dataset from upload through cluster analysis, inspect evidence, review a hypothesis, create and update an intervention, and see measurement in a working demo.

### P1 — Useful polish after P0
- Alerts for recurrence spikes and fast-close-return.
- Ward/block map with a table fallback.
- Metrics/evaluation page.
- Expanded audit-log interface.
- Additional accessibility and deployment hardening.

### Explicitly out of scope for hackathon MVP
- Live integration with CM Helpline or government APIs.
- Citizen-facing complaint submission.
- Autonomous decisions or automated complaint closure/escalation.
- Officer performance scoring.
- Production-scale multi-agency integration.
- Claims of causal impact from before/after comparisons alone.

## 7. Screens and their purpose

| Screen | Purpose | Key elements |
|---|---|---|
| Overview | Prioritize issues | Fix-first queue, headline indicators, alerts |
| Upload & Run | Safely initiate analysis | CSV upload, schema validation, errors, run status |
| Clusters | Explore recurring patterns | Search, filters, recurrence ranking, location/time |
| Cluster Detail | Review evidence and explanation | Complaints, signals, hypothesis, review controls, action creation |
| Interventions | Execute prevention work | Owners/roles, due dates, status, baseline and follow-up |
| Map | Explore geography | Map where feasible; accessible table alternative |
| Alerts | Identify emerging problems | Spike/repeat/fast-close-return alerts |
| Metrics | Evaluate project performance | Measured metrics, definitions, caveats |
| Audit Log | Trace system activity | Upload, run, model output, review, intervention events |

## 8. Root-cause taxonomy and signals

### Root-cause taxonomy
- `STAFF_SHORTAGE`
- `PROCESS_DELAY`
- `INFRA_FAULT`
- `RULE_CONFUSION`
- `POOR_COMMUNICATION`
- `HANDOFF_LOOP`
- `FIELD_VERIFICATION_GAP`
- `MATERIAL_SUPPLY_GAP`
- `OTHER_UNCLEAR`

Root-cause outputs are hypotheses. Evidence must be shown and officers must be able to reject or edit them.

### Signals
- Repeat complaint rate
- Reopen rate
- Fast-close-return signal
- SLA gap
- Trend/spike detection

**Fast-close-return definition in the project methodology:** closure duration below 25% of the category median closure duration, followed by a repeat complaint within the defined recurrence window. It is a diagnostic signal—not proof of misconduct or definitive failure.

## 9. Synthetic data and demonstration strategy

Use the synthetic-data specification (document 13) as the source for dataset generation and checks. Planned dataset characteristics:

- Approximately 8,000 records over 12 months
- 3 departments and 5 districts
- Hindi, English, and Hinglish text
- Approximately 45% Hindi, 35% English, and 20% Hinglish
- Approximately 60% background records and 40% planted patterns
- Separate ground-truth labels to avoid leakage; 70/30 train/test split where applicable

Planted scenarios:
1. Recurring water-supply failure
2. Pension-processing delay
3. Garbage/staff shortage
4. Scheme eligibility confusion
5. Poor communication
6. Departmental handoff loop
7. Closure without field verification
8. Sudden complaint spike
9. Unclear/noisy complaints

Synthetic data demonstrates a controlled prototype. It does not establish real-world effectiveness. Avoid overly obvious text templates and report actual measured results only.

## 10. Evaluation and evidence mapping

| Evaluation question | Feature / evidence | Measurement |
|---|---|---|
| Does the system find similar complaints? | Embedding/clustering pipeline | Cluster quality on labeled hold-out data; report actual ARI/purity or appropriate metric |
| Can root-cause suggestions be reviewed? | Evidence-backed hypothesis + review UI | Acceptance/edit/rejection rates; clearly describe sample and limitations |
| Does it surface repeat problems? | Recurrence signals and Fix-first queue | Repeat complaint rate and detection latency on dataset |
| Does it support preventive action? | Intervention workflow | Action completion rate and before/after indicator |
| Is the system trustworthy and traceable? | Validation, redaction, role checks, audit | Tests and demonstrable audit records |

Do not fabricate performance figures or present synthetic data as real government outcomes. Before/after comparisons are descriptive unless a valid causal design is established.

## 11. Security, privacy, and governance guardrails

- Redact PII before storage and before external model calls; test the redaction process rather than relying on regex assumptions.
- Restrict uploads and validate file types, sizes, and fields.
- Enforce role and district authorization server-side.
- Keep model/API keys server-side.
- Limit external model input to redacted, relevant evidence.
- Log important system actions and human review decisions.
- Provide evidence IDs and validation for generated hypotheses.
- Keep human review in the loop for intervention decisions.
- Provide table alternatives for map-only information and keyboard-accessible workflows.
- Clearly label synthetic data and analysis runs.

## 12. Build sequence and milestones

| Phase | Deliverable | Exit check |
|---|---|---|
| 0 | Repository setup, structure, tooling | Frontend/backend start and basic checks pass |
| 1 | Configuration, DB, migrations, auth, role checks | Auth/access tests pass |
| 2 | Synthetic-data generator and sample CSV | Generator and specification checks pass |
| 3 | Ingestion, validation, redaction, language tagging | Ingest/redaction tests pass; stored data verified |
| 4 | Embeddings, cache, fallback, clustering | Planted patterns evaluated and results recorded |
| 5 | Deterministic signals, root-cause adapter, validation, fallback, audit | Hand-calculated fixtures match; LLM-off path works |
| 6 | Overview, cluster list, cluster detail, review | Keyboard-accessible review path works |
| 7 | Intervention loop and measurement | End-to-end MVP demo works |
| 8 | Alerts, map/table, metrics, audit UI | Features tested |
| 9 | Quality, accessibility, security | Evidence and test results recorded |
| 10 | Deployment, submission materials, backup demo | Deployment smoke tests and submission checklist complete |

**Priority rule:** complete Phases 0–7 first. Do not spend time on maps, visual polish, or extra dashboards while the end-to-end core loop is incomplete.

## 13. Single-source-of-truth documentation rule

- Treat `nivara-docs/docs/` as the updated documentation set while the repository is being reconciled.
- This blueprint is the master product alignment and scope reference.
- Detailed specifications in documents 02–13 define the requirements and implementation details.
- If code, this blueprint, and detailed documents conflict, stop and identify the conflict; do not silently choose or invent a new requirement.
- The repository currently contains an older top-level `docs/` set and an updated `nivara-docs/docs/` set. Reconcile or clearly label the older set before giving coding agents the repository as context to prevent mixed instructions.

## 14. Definition of a successful hackathon demo

The demo should reliably show this complete narrative using clearly labeled synthetic data:

**Repeated complaints → a visible pattern → supporting evidence and calculated signals → a reviewable root-cause hypothesis → officer decision → preventive intervention → recurrence measurement.**

The product should make the problem and the decision understandable before showcasing AI. The AI should assist the workflow—not be the workflow.

---

**North-star message:** Nivara helps departments identify and prevent recurring public-service failures, rather than merely processing complaints one by one.
