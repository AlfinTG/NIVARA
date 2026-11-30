# 07 UI/UX Specification

*Nivara: dashboard screens, navigation, UX states and accessibility*

## 1. Design principle
The interface should not look like a generic analytics template. It answers one question first: **what should I fix first so complaints stop coming back?** The home screen is a ranked action queue, not a wall of charts.

## 2. Users and context
Officers who are busy, may use shared office computers, and read Hindi and English. Screens must be quick to scan, work with a keyboard, and never hide how a conclusion was reached.

## 3. Navigation map
- **Sign in**
- **Overview** (default after sign in)
- **Upload & Run** (supervisor)
- **Clusters** > **Cluster detail**
- **Interventions** (board)
- **Map**
- **Alerts**
- **Metrics**
- **Audit log** (admin)
- **Settings** (language, thresholds visible, read-only for officers)

A left navigation with a skip-to-content link; the current page is marked with `aria-current`.

## 4. Screens

### 4.1 Sign in
Email and password, clear error text, no hint about which field was wrong beyond a generic message. When `VITE_SHOW_DEMO_ACCOUNTS=true`, a labeled "Demo accounts" panel appears on the right side (stacked below on narrow screens) listing the seeded synthetic reviewer accounts (`officer`, `supervisor`, `admin`) with their scope descriptions, the optional `VITE_DEMO_PASSWORD` (if set), and a "Fill sign-in form" button per role that populates the inputs without auto-submitting.

### 4.2 Overview: the fix-first queue
- Top row: summary figures (in Phase 6: two tiles — **Clusters to review** and **Clusters in scope**; remaining tiles and alerts side panel arrive in Phase 8), each with a one-line definition.
- Main area: ranked list of clusters by impact (size times repeat rate), each row showing service, area, likely root cause, confidence badge and a status.
- Side panel: newest alerts (Phase 8).
- A banner states that the data is synthetic in the demo.

### 4.3 Upload & Run
Drag-and-drop plus a normal file button, a column checklist, a row-level error report, and a Run button with step-by-step progress (clean, group, measure, hypothesize). A run record is shown afterwards with counts and any fallback used.

### 4.4 Clusters list
Filters for department, district, root cause and status (language filter omitted because language is per complaint, not per cluster); sortable columns; pagination; the same data is always a real HTML table.

### 4.5 Cluster detail (the core screen)
- Header: service, area, time span, size.
- Signals block: repeat rate, reopen rate, fast-close-return, with plain-language meaning.
- Hypothesis block: root cause, confidence, summary, a clear label that this is a hypothesis.
- Evidence block: the cited complaints, redacted, with dates and statuses.
- Timeline: complaints and closures over time, showing closure followed by return.
- Review controls: Accept, Edit cause, Reject, with a note field; review history shows reviewer role and date only (never email or user ID).
- Suggested actions: templates the officer can adopt and edit into an intervention (officer/supervisor; admin sees a no-permission note).

### 4.6 Interventions board
Columns: Proposed, Accepted, In progress, Done, with a Dropped list shown below the columns. Each card shows action, owner role, due date, and for completed ones the before and after repeat rates with window counts (or a pending-data note when the follow-up window is not covered by the data) and a plain note that this shows association, not proof. Status moves use role-filtered action buttons (no drag-and-drop).

### 4.7 Map
A schematic tile map grouped by district with one labelled row per block and one tile per ward. Each tile shows the ward code, repeat rate percentage, intensity level with an icon (`Low` <25%, `Medium` 25–49%, `High` ≥50%, `No data`), and complaint count (never colour alone). A legend lists each level with a swatch, icon, and threshold. A sortable area data table is rendered beside the tiles on wide screens and below on narrow screens. Selecting a tile sets `aria-pressed`, filters the table, and supports filtering the cluster list via URL query (`?area=...`). **Deviation:** No Leaflet or geographic basemap is used because ward codes are fictional and no real coordinates exist (docs 06, 08, 13).

### 4.8 Alerts
List with severity, cluster link, time raised, and Acknowledge.

### 4.9 Metrics
The five success measures with their formulas, the data window, and a note that figures come from synthetic data.

### 4.10 Audit log
Filterable table of AI outputs, reviews and intervention changes, with actor and time. Read-only.

## 5. UX states (every data screen must define all)

| State | Behavior |
|---|---|
| Loading | Skeleton rows and an `aria-busy` region |
| Empty | Plain message and the next step (for example upload data) |
| Error | Short cause, a retry button, no technical trace |
| Partial | Show what loaded and mark what failed |
| No permission | Explain the role needed |
| Fallback in use | Visible note when rules replaced the LLM |
| Low confidence | Weak-hypothesis styling and wording |

## 6. Accessibility specification
- Semantic landmarks (`header`, `nav`, `main`), one `h1` per page, ordered headings.
- All controls reachable and operable by keyboard; visible focus ring; no keyboard traps; logical tab order.
- Form fields have visible labels; errors are tied to fields with `aria-describedby` and announced in a live region.
- Contrast at least WCAG AA (4.5:1 for text, 3:1 for large text and UI parts).
- Never use color alone: severity uses text plus an icon; map areas also appear in a table.
- Charts have a text summary and a data table alternative.
- Tables use `th` with scope; sortable headers are buttons with `aria-sort`.
- Language toggle sets the `lang` attribute; Hindi font stack renders Devanagari correctly.
- Respect reduced-motion settings; no auto-playing motion.
- Targets are large enough to tap; layout is responsive down to a small laptop and tablet.

## 7. Visual direction
Calm, official, high legibility: a light theme with strong contrast, one accent color for actions, a restrained severity scale (text plus icon), generous spacing, and a clear typographic scale. No decorative effects that cost readability. Design tokens (colors, spacing, type) live in one file.

## 8. Microcopy rules
Plain words, no jargon. Say hypothesis, not finding. Say closed but returned, not failed closure. Never name or imply blame for an individual officer.

## 9. Component inventory
Summary tile, ranked cluster row, confidence badge, signal meter with text, evidence card, timeline, review panel, intervention card, alert item, data table with sorting, file dropzone, step progress, empty state, error banner, language toggle, area tile map.
