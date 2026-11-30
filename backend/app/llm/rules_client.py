"""Rule-based root-cause hint engine using signals and bilingual keyword matching.

Keywords cover English, Hindi (Devanagari), and Hinglish from general domain
vocabulary (not copied from synthetic generator templates).
Rules never output HANDOFF_LOOP in v1. Confidence is capped at 0.6;
OTHER_UNCLEAR gets 0.2.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.llm.base import MAX_SUMMARY_CHARS, ComplaintSample
from app.models.enums import RootCauseCode
from app.services.signals import ClusterSignals

MAX_RULE_EVIDENCE = 10

_POOR_COMMUNICATION_KEYWORDS: tuple[str, ...] = (
    "no update",
    "no information",
    "no response",
    "not informed",
    "no reply",
    "no status",
    "status not updated",
    "कोई जानकारी नहीं",
    "कोई अपडेट नहीं",
    "सूचना नहीं",
    "जवाब नहीं",
    "कोई सूचना",
    "अपडेट नहीं",
    "jankari nahi",
    "update nahi",
    "koi jawab nahi",
    "bataya nahi",
    "soochana nahi",
    "status nahi",
)

_RULE_CONFUSION_KEYWORDS: tuple[str, ...] = (
    "eligibility",
    "eligible",
    "ineligible",
    "rejected",
    "rejection",
    "document",
    "documents",
    "guideline",
    "guidelines",
    "criteria",
    "rule",
    "rules",
    "पात्रता",
    "नियम",
    "दस्तावेज",
    "कागज",
    "अस्वीकृत",
    "खारिज",
    "niyam",
    "patrata",
    "dastavez",
    "kagaz",
    "reject",
)

_STAFF_SHORTAGE_KEYWORDS: tuple[str, ...] = (
    "staff",
    "worker",
    "workers",
    "employee",
    "employees",
    "shortage",
    "vacant",
    "manpower",
    "vehicle",
    "driver",
    "operator",
    "कर्मचारी",
    "कर्मचारियों की कमी",
    "स्टाफ",
    "गाड़ी नहीं",
    "ड्राइवर",
    "सफाईकर्मी",
    "karmchari",
    "staff ki kami",
    "gaadi nahi",
    "worker nahi",
)

_INFRA_FAULT_KEYWORDS: tuple[str, ...] = (
    "pipe",
    "pipeline",
    "leak",
    "leakage",
    "broken",
    "burst",
    "valve",
    "pump",
    "motor",
    "transformer",
    "drain",
    "manhole",
    "pothole",
    "पाइप",
    "लीकेज",
    "टूटा",
    "टूट",
    "वाल्व",
    "पंप",
    "मोटर",
    "नाली",
    "गड्ढा",
    "खराबी",
    "मरम्मत",
    "paip",
    "pipeline",
    "toota",
    "toot",
    "kharab",
    "kharabi",
    "naali",
    "nali",
    "leak",
)

_MATERIAL_SUPPLY_KEYWORDS: tuple[str, ...] = (
    "material",
    "stock",
    "spare",
    "part",
    "parts",
    "equipment",
    "chemical",
    "chlorine",
    "cement",
    "सामग्री",
    "स्टॉक",
    "सामान",
    "उपकरण",
    "पुर्जे",
    "samaan",
    "samagri",
    "stock nahi",
)

_SUMMARY_TEMPLATES: dict[RootCauseCode, str] = {
    RootCauseCode.POOR_COMMUNICATION: (
        "Possible cause (hypothesis): citizens report missing status updates or responses."
    ),
    RootCauseCode.RULE_CONFUSION: (
        "Possible cause (hypothesis): recurring confusion over eligibility rules or documents."
    ),
    RootCauseCode.STAFF_SHORTAGE: (
        "Possible cause (hypothesis): shortage of ground staff or collection vehicles."
    ),
    RootCauseCode.FIELD_VERIFICATION_GAP: (
        "Possible cause (hypothesis): tickets closed rapidly without field verification."
    ),
    RootCauseCode.INFRA_FAULT: (
        "Possible cause (hypothesis): recurring physical infrastructure or line fault."
    ),
    RootCauseCode.PROCESS_DELAY: (
        "Possible cause (hypothesis): processing delays beyond standard resolution timelines."
    ),
    RootCauseCode.MATERIAL_SUPPLY_GAP: (
        "Possible cause (hypothesis): shortage of required materials or spare parts."
    ),
    RootCauseCode.OTHER_UNCLEAR: (
        "Possible cause (hypothesis): unclear pattern requiring manual officer review."
    ),
}


@dataclass(frozen=True)
class RuleHintResult:
    """Output of the deterministic rule-hint engine."""

    root_cause_code: RootCauseCode
    confidence: float
    summary: str
    evidence_ids: list[str]
    rule_name: str


def _keyword_matches(
    samples: Sequence[ComplaintSample], keywords: tuple[str, ...]
) -> list[ComplaintSample]:
    matched: list[ComplaintSample] = []
    for s in samples:
        low = s.text_redacted.lower()
        if any(kw in low for kw in keywords):
            matched.append(s)
    return matched


def evenly_spaced_sample(
    samples: Sequence[ComplaintSample], limit: int = MAX_RULE_EVIDENCE
) -> list[ComplaintSample]:
    """Select up to `limit` evenly time-spaced complaints."""
    ordered = sorted(samples, key=lambda s: (s.created_at, str(s.id)))
    n = len(ordered)
    if n <= limit:
        return ordered
    if limit <= 1:
        return [ordered[0]]
    indices = sorted({round(i * (n - 1) / (limit - 1)) for i in range(limit)})
    return [ordered[i] for i in indices]


def compute_rule_hint(
    signals: ClusterSignals,
    samples: Sequence[ComplaintSample],
) -> RuleHintResult:
    """Apply ordered rule-hint table (first match wins)."""
    ordered = sorted(samples, key=lambda s: (s.created_at, str(s.id)))
    n = len(ordered)
    if n == 0:
        return RuleHintResult(
            root_cause_code=RootCauseCode.OTHER_UNCLEAR,
            confidence=0.2,
            summary=_SUMMARY_TEMPLATES[RootCauseCode.OTHER_UNCLEAR][:MAX_SUMMARY_CHARS],
            evidence_ids=[],
            rule_name="rule_8_default",
        )

    comm_hits = _keyword_matches(ordered, _POOR_COMMUNICATION_KEYWORDS)
    if len(comm_hits) / n >= 0.40:
        return _build_result(
            RootCauseCode.POOR_COMMUNICATION, 0.55, comm_hits, ordered, "rule_1_comm"
        )

    rule_hits = _keyword_matches(ordered, _RULE_CONFUSION_KEYWORDS)
    if len(rule_hits) / n >= 0.40:
        return _build_result(
            RootCauseCode.RULE_CONFUSION, 0.55, rule_hits, ordered, "rule_2_rules"
        )

    staff_hits = _keyword_matches(ordered, _STAFF_SHORTAGE_KEYWORDS)
    if len(staff_hits) / n >= 0.30:
        return _build_result(
            RootCauseCode.STAFF_SHORTAGE, 0.55, staff_hits, ordered, "rule_3_staff"
        )

    infra_hits = _keyword_matches(ordered, _INFRA_FAULT_KEYWORDS)
    if signals.fast_close_share >= 0.5 and (
        signals.reopen_rate >= 0.3 or signals.fast_close_return_rate >= 0.4
    ):
        if len(infra_hits) / n >= 0.40:
            return _build_result(
                RootCauseCode.INFRA_FAULT, 0.55, infra_hits, ordered, "rule_4_fast_close_infra"
            )
        return _build_result(
            RootCauseCode.FIELD_VERIFICATION_GAP, 0.55, [], ordered, "rule_4_field_verification"
        )

    if len(infra_hits) / n >= 0.40:
        return _build_result(RootCauseCode.INFRA_FAULT, 0.55, infra_hits, ordered, "rule_5_infra")

    if signals.share_over_standard >= 0.5 and signals.reopen_rate >= 0.2:
        return _build_result(RootCauseCode.PROCESS_DELAY, 0.50, [], ordered, "rule_6_process_delay")

    mat_hits = _keyword_matches(ordered, _MATERIAL_SUPPLY_KEYWORDS)
    if len(mat_hits) / n >= 0.40:
        return _build_result(
            RootCauseCode.MATERIAL_SUPPLY_GAP, 0.50, mat_hits, ordered, "rule_7_material"
        )

    return _build_result(RootCauseCode.OTHER_UNCLEAR, 0.20, [], ordered, "rule_8_default")


def _build_result(
    code: RootCauseCode,
    confidence: float,
    matched: list[ComplaintSample],
    ordered: list[ComplaintSample],
    rule_name: str,
) -> RuleHintResult:
    chosen = (
        evenly_spaced_sample(matched, MAX_RULE_EVIDENCE)
        if matched
        else evenly_spaced_sample(ordered, MAX_RULE_EVIDENCE)
    )
    return RuleHintResult(
        root_cause_code=code,
        confidence=min(confidence, 0.6),
        summary=_SUMMARY_TEMPLATES[code][:MAX_SUMMARY_CHARS],
        evidence_ids=[str(s.id) for s in chosen],
        rule_name=rule_name,
    )
