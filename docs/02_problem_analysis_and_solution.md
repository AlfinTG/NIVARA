# 02 Problem Analysis & Solution

*Nivara: Grievance Root-Cause Intelligence and Repeat-Complaint Prevention*

## 1. Problem breakdown

### 1.1 What happens today
A citizen files a grievance. It is routed to a department, handled as one ticket, and closed. If the underlying fault is still there, the same kind of complaint arrives again from the same area. Each repeat is treated as new.

### 1.2 The actual problem
The system measures **ticket speed**, not **problem resolution**. Nobody sees that 40 tickets are really one broken process. The brief states this directly: the goal is fewer repeat complaints, not merely faster complaint classification.

### 1.3 Problem tree
- **Symptom:** repeat complaints about the same service in the same area.
- **Direct causes:** tickets closed without fixing the cause; no cross-ticket view; no feedback on whether an action worked.
- **Root causes (examples):** staff shortage, slow process, recurring infrastructure fault, unclear scheme rules, no update to the citizen, department-to-department handoff loops, closure without a field check.
- **Effect:** citizen frustration, wasted officer time, loss of trust in the helpline.

### 1.4 Who is affected
- **Citizens:** repeat the same complaint without a lasting fix.
- **District and department officers:** drown in tickets, lack a view of what to fix first.
- **Department heads and the Public Service Management Department:** cannot see which services keep failing.

## 2. Existing landscape and the gap
From the brief: CM Helpline 181, departmental grievance workflows and public-service delivery portals. These are ticket-oriented. We have not benchmarked their internal analytics, so we make no claim about what they lack beyond what the brief says. The gap we address: a layer above tickets that finds recurring patterns, proposes root causes, recommends prevention and tracks whether it worked.

## 3. Solution logic

**Hypothesis chain:**
1. Repeat complaints cluster around specific service, location and time patterns.
2. If we group similar complaints and measure resolution quality, we can see which fixes did not hold.
3. Each pattern usually points to one of a small set of root-cause types.
4. If an officer gets an evidence-backed hypothesis and a suggested action, they can act on the cause.
5. If actions are tracked, we can show whether repeat complaints fell.

**Design principles:**
- Advisory only, never automated action against people.
- Evidence for every AI claim.
- Closed does not mean fixed.
- Simple, explainable methods before complex ones.

## 4. Workflow
1. **Ingest** de-identified complaint data (CSV in the demo).
2. **Clean** by redacting PII and tagging language.
3. **Group** similar complaints into clusters inside department and category.
4. **Measure** repeat rate, reopen rate and fast-close-then-return.
5. **Hypothesize** a root cause from the fixed taxonomy, with a confidence score and cited complaints.
6. **Review**: the officer accepts, edits or rejects.
7. **Intervene**: the officer creates a preventive action from a suggested template.
8. **Track**: Nivara compares repeat rate before and after the action.
9. **Learn**: officer decisions feed acceptance-rate metrics and future threshold tuning.

## 5. Scope

**In scope:** CSV ingest, redaction, Hindi/English handling, clustering, repeat and quality signals, root-cause hypotheses, intervention tracking, alerts, ward/block map, metrics, audit log.

**Out of scope (and why):**
- Speech-to-text: optional in the brief and needs consent.
- Live integration with CM Helpline systems: no access.
- Person-level scoring of officers or citizens: violates the guardrails.
- Automated closure or escalation: advisory only.

## 6. Success measures (from the brief) and how Nivara reports them

| Measure | How computed in Nivara |
|---|---|
| Classification F1 | Category/taxonomy classifier on a labeled hold-out set (synthetic) |
| Root-cause review acceptance | Accepted, edited and rejected shown separately; headline figure is accepted divided by all reviews, with edited reported beside it. |
| Repeat complaint rate | Repeat complaints divided by total, per period and area |
| Time to identify emerging issue | Time from cluster start to first alert |
| Action closure rate | Completed interventions divided by created |

## 7. What makes it different
- Cluster and root-cause view instead of single-ticket labels.
- Resolution-quality signals that expose fake closure.
- A full loop from detection to measured outcome.
- Governance built in: redaction, audit, human review.

## 8. Assumptions and open questions
- Baseline volumes and real field names should be requested from the department (the brief says so). We use synthetic data until then.
- Repeat window (30 days) and thresholds are defaults to be tuned with officers.
- Association between an action and a drop in repeats is not proof of causation. We say so.
