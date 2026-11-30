"""Static, reviewed preventive action templates mapped from root-cause codes."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import RootCauseCode


@dataclass(frozen=True)
class ActionTemplate:
    """One preventive action template for a root-cause code."""

    template_id: str
    action_text: str
    owner_role: str
    suggested_due_days: int


TEMPLATES_BY_CAUSE: dict[RootCauseCode, tuple[ActionTemplate, ...]] = {
    RootCauseCode.INFRA_FAULT: (
        ActionTemplate(
            template_id="INFRA_1",
            action_text="Inspect the recurring fault site and repair the damaged line or asset.",
            owner_role="Junior Engineer (Field Maintenance)",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="INFRA_2",
            action_text=(
                "Schedule preventive maintenance and valve/equipment checks in the affected area."
            ),
            owner_role="Assistant Engineer (Operations)",
            suggested_due_days=14,
        ),
        ActionTemplate(
            template_id="INFRA_3",
            action_text=(
                "Conduct a root-asset pressure or structural audit across the affected ward."
            ),
            owner_role="Executive Engineer",
            suggested_due_days=21,
        ),
    ),
    RootCauseCode.STAFF_SHORTAGE: (
        ActionTemplate(
            template_id="STAFF_1",
            action_text=(
                "Review shift rosters and temporarily redeploy field crew to the affected route."
            ),
            owner_role="Sanitation & Field Supervisor",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="STAFF_2",
            action_text=(
                "Reallocate available collection vehicles or standby operators to cover backlog."
            ),
            owner_role="Transport & Fleet Coordinator",
            suggested_due_days=10,
        ),
    ),
    RootCauseCode.PROCESS_DELAY: (
        ActionTemplate(
            template_id="PROC_1",
            action_text="Audit pending queue bottlenecks and clear overdue verification steps.",
            owner_role="Block Nodal Officer",
            suggested_due_days=10,
        ),
        ActionTemplate(
            template_id="PROC_2",
            action_text="Set a weekly backlog review camp to batch-process stalled applications.",
            owner_role="Department Processing Desk",
            suggested_due_days=14,
        ),
    ),
    RootCauseCode.RULE_CONFUSION: (
        ActionTemplate(
            template_id="RULE_1",
            action_text=(
                "Publish a plain-language checklist of eligibility rules and required documents."
            ),
            owner_role="Public Information Desk",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="RULE_2",
            action_text=(
                "Hold a ward-level helpdesk camp to clarify scheme criteria and form steps."
            ),
            owner_role="Block Facilitation Office",
            suggested_due_days=14,
        ),
    ),
    RootCauseCode.POOR_COMMUNICATION: (
        ActionTemplate(
            template_id="COMM_1",
            action_text="Enable proactive status updates at each stage of complaint handling.",
            owner_role="Grievance Cell Coordinator",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="COMM_2",
            action_text=(
                "Send clear closure explanations with next-step contact details for citizens."
            ),
            owner_role="Department Helpdesk",
            suggested_due_days=10,
        ),
    ),
    RootCauseCode.FIELD_VERIFICATION_GAP: (
        ActionTemplate(
            template_id="VERIF_1",
            action_text=(
                "Require an on-site verification checklist before closing recurring tickets."
            ),
            owner_role="Field Inspection Office",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="VERIF_2",
            action_text=(
                "Spot-check recently closed cases in the affected area for physical resolution."
            ),
            owner_role="District Quality Assurance Desk",
            suggested_due_days=14,
        ),
    ),
    RootCauseCode.MATERIAL_SUPPLY_GAP: (
        ActionTemplate(
            template_id="MAT_1",
            action_text="Replenish critical spare parts and consumables at the local ward store.",
            owner_role="Store & Procurement Office",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="MAT_2",
            action_text="Establish minimum stock reorder thresholds for recurring repair items.",
            owner_role="Department Supply Desk",
            suggested_due_days=14,
        ),
    ),
    RootCauseCode.HANDOFF_LOOP: (
        ActionTemplate(
            template_id="HAND_1",
            action_text=(
                "Agree single-office ownership across departments for this recurring issue."
            ),
            owner_role="District Coordination Desk",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="HAND_2",
            action_text=(
                "Define a joint escalation protocol so cross-department cases are not bounced."
            ),
            owner_role="Inter-Departmental Nodal Office",
            suggested_due_days=14,
        ),
    ),
    RootCauseCode.OTHER_UNCLEAR: (
        ActionTemplate(
            template_id="OTHER_1",
            action_text=(
                "Conduct a field visit in the affected area to understand the recurring issue."
            ),
            owner_role="Area Field Office",
            suggested_due_days=7,
        ),
        ActionTemplate(
            template_id="OTHER_2",
            action_text=(
                "Review sample complaints with local staff to classify the underlying bottleneck."
            ),
            owner_role="Department Nodal Desk",
            suggested_due_days=10,
        ),
    ),
}


def get_templates_for_cause(code: RootCauseCode) -> tuple[ActionTemplate, ...]:
    """Return static action templates for the given root-cause code."""
    return TEMPLATES_BY_CAUSE[code]
