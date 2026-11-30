# 06 Data Model & Data Dictionary

*Nivara: entities, fields, relationships and constraints*

## 1. Entities and relationships
- A **department** has many **categories**.
- A **category** has one **service standard** (target days to resolve).
- A **complaint** belongs to one department and category, optionally to one **cluster**.
- A **cluster** has many complaints, one root-cause code, many **reviews**, many **alerts**, and many **interventions**.
- An **intervention** belongs to one cluster and one creator (**user**).
- A **review** belongs to one cluster and one officer (**user**).
- **audit_log** records events about any of the above.
- A **pipeline_run** records one execution of the pipeline.

## 2. Conventions
- Primary keys are UUIDs generated in the app, stored as text-compatible UUIDs so SQLite and Postgres behave the same. Check SQLAlchemy 2's generic `Uuid` type in the official docs before using it.
- Timestamps are UTC, stored as ISO 8601.
- Enumerations are enforced with database check constraints and Pydantic enums.
- No raw PII columns exist anywhere.

## 3. Data dictionary

### users

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | User id |
| email | text | unique, not null | Login id |
| password_hash | text | not null | bcrypt hash |
| role | text | enum: officer, supervisor, admin | Access role |
| district_scope | text | nullable | District limit for officers |
| department_scope | uuid | FK, nullable | Department limit for supervisors |
| is_active | boolean | default true | Disabled users cannot log in |

Rule: officer requires `district_scope`; supervisor requires `department_scope`; admin has neither (check constraint by role).

### departments and categories

| Field | Type | Constraints | Description |
|---|---|---|---|
| departments.id | uuid | PK | Department id |
| departments.name | text | unique, not null | Name |
| categories.id | uuid | PK | Category id |
| categories.department_id | uuid | FK, not null | Parent department |
| categories.name | text | not null | Service category |

### service_standards

| Field | Type | Constraints | Description |
|---|---|---|---|
| category_id | uuid | PK, FK | Category |
| standard_days | integer | > 0 | Target days to resolve |

### complaints

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Complaint id |
| ref_hash | text | unique, not null | Salted hash of the source reference; the raw reference is not stored |
| department_id | uuid | FK, not null | Department |
| category_id | uuid | FK, not null | Category |
| text_redacted | text | not null, max length set | Redacted complaint text |
| language | text | enum: hi, en, mixed | Tagged language |
| district | text | not null | District |
| block | text | nullable | Block |
| ward | text | nullable | Ward or village code at suitable aggregation |
| created_at | timestamp | not null | Filing time |
| closed_at | timestamp | nullable, >= created_at | Closure time |
| status | text | enum: open, closed, reopened | Current status |
| reopen_count | integer | >= 0 | Times reopened |
| citizen_feedback | integer | nullable, 1 to 5 | Satisfaction if available |
| cluster_id | uuid | FK, nullable | Assigned cluster |
| is_repeat | boolean | default false | Computed repeat flag |

### clusters

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Cluster id |
| department_id, category_id | uuid | FK | Block the cluster belongs to |
| district, block, ward | text | nullable | Dominant location of the cluster |
| location_level | text | enum: ward, block, district | Level at which the cluster is located |
| location_share | real | 0 to 1 | Share of complaints at that location |
| size | integer | >= 3 | Number of complaints |
| repeat_rate | real | 0 to 1 | Repeat measure |
| reopen_rate | real | 0 to 1 | Reopen measure |
| fast_close_return_rate | real | 0 to 1 | Closed fast then returned |
| root_cause_code | text | enum from taxonomy | Hypothesis |
| confidence | real | 0 to 1 | Model or rule confidence |
| source | text | enum: llm, rules | What produced the hypothesis |
| summary | text | not null | Short explanation |
| evidence_ids | json | list of complaint ids | Cited complaints |
| first_seen, last_seen | timestamp | not null | Time span |
| status | text | enum: new, reviewed, actioned, resolved | Workflow state |

> **Note:** `repeat_rate`, `reopen_rate`, `fast_close_return_rate`, `root_cause_code`, `confidence`, `source`, `summary`, and `evidence_ids` are nullable only between Phase 4 clustering and the end of the pipeline (Phase 5). A completed Phase 5 pipeline run leaves none of these fields null.

### root_causes (taxonomy)

| Field | Type | Constraints | Description |
|---|---|---|---|
| code | text | PK | For example INFRA_FAULT |
| label | text | not null | Display name (English and Hindi) |
| description | text | not null | Definition shown to officers |

### reviews

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Review id |
| cluster_id | uuid | FK, not null | Reviewed cluster |
| officer_id | uuid | FK, not null | Reviewer |
| decision | text | enum: accepted, edited, rejected | Outcome |
| edited_code | text | nullable, taxonomy enum | Officer's replacement cause |
| note | text | nullable | Reason |
| created_at | timestamp | not null | Time |

Multiple reviews per cluster are allowed; the latest review (by `created_at`) is the current decision.

### interventions

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Intervention id |
| cluster_id | uuid | FK, not null | Target cluster |
| action_text | text | not null | What will be done |
| owner_role | text | not null | Responsible role or office |
| status | text | enum: proposed, accepted, in_progress, done, dropped | Progress |
| due_date | date | nullable | Target date |
| created_by | uuid | FK, not null | Creator |
| created_at, closed_at | timestamp | closed_at nullable | Timing |
| baseline_repeat_rate | real | nullable | Repeat rate before the action |
| post_repeat_rate | real | nullable | Repeat rate after a follow-up window |
| baseline_window_count | integer | nullable, >= 0 | Complaints in the baseline window |
| post_window_count | integer | nullable, >= 0 | Complaints in the post window |

Intervention status transitions: `proposed -> accepted` (supervisor), `proposed -> dropped` (officer/supervisor), `accepted -> in_progress` (officer/supervisor), `in_progress -> done` (officer/supervisor), `accepted/in_progress -> dropped` (supervisor); `done` and `dropped` are terminal. Accepting an intervention promotes the cluster from `new` or `reviewed` to `actioned` (never moves backwards, never sets `resolved` in v1). Baseline repeat rate at creation is measured over `INTERVENTION_WINDOW_WEEKS` ending at `as_of_data` (latest `created_at` in the cluster, not `now()`). Post repeat rate on `done` is computed only if `as_of_data >= closed_at + window`; otherwise both post fields remain null.

### alerts

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Alert id |
| cluster_id | uuid | FK, not null | Related cluster |
| type | text | enum: spike, repeat_surge, fast_close_return | Alert kind |
| severity | text | enum: low, medium, high | Severity |
| created_at | timestamp | not null | Time raised |
| acknowledged | boolean | default false | Seen by an officer |

### audit_log

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Entry id |
| timestamp | timestamp | not null | Event time |
| actor_id | uuid | nullable | User or null for system |
| action | text | not null | For example cluster.root_cause.generated |
| entity, entity_id | text | not null | What changed |
| input_hash | text | nullable | Hash of the inputs used |
| output_snapshot | json | nullable | Output as produced |

The audit table is append-only: no update or delete routes exist.

### pipeline_runs

| Field | Type | Constraints | Description |
|---|---|---|---|
| id | uuid | PK | Run id |
| started_at, finished_at | timestamp | finished_at nullable | Timing |
| status | text | enum: running, completed, failed | Outcome |
| triggered_by | uuid | FK, not null | User who ran it |
| complaints_processed | integer | >= 0 | Row count |
| clusters_written | integer | >= 0 | Cluster count |
| embedding_method | text | enum: model, tfidf | What was used |
| llm_clusters, rules_clusters | integer | >= 0 | Hypotheses by source |
| config_snapshot | json | not null | Thresholds used |
| library_versions | json | not null | Versions used |
| error_code | text | nullable | Code only, never complaint text |

## 4. Indexes
- complaints: (department_id, category_id, ward, created_at), (cluster_id), (status)
- clusters: (root_cause_code), (last_seen), (department_id, district)
- interventions: (cluster_id, status)
- audit_log: (timestamp), (entity, entity_id)
- pipeline_runs: (started_at)

## 5. Integrity rules
- A complaint's `closed_at` cannot precede `created_at`.
- A cluster must have at least 3 complaints.
- `evidence_ids` must all belong to the cluster (checked in service code and tests).
- Deleting a user does not delete audit rows; users are deactivated instead.

## 6. Privacy and retention
- Stored text is redacted only.
- Location is kept at ward or block level.
- Demo retention: data is synthetic and resettable. A real pilot would define retention with the department.
