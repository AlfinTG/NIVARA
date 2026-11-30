"""Root-cause hypothesis orchestration: rules, LLM call, validation, fallback, audit."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from app.core.config import get_settings
from app.llm.base import MAX_SUMMARY_CHARS, ComplaintSample, LLMAdapter, RootCauseHypothesisSchema
from app.llm.gemini_client import GeminiClient, is_gemini_sdk_available
from app.llm.prompts import PROMPT_VERSION, build_root_cause_prompts
from app.llm.rules_client import compute_rule_hint
from app.models.enums import ClusterSource, RootCauseCode
from app.models.orm.ops import AuditLog
from app.services.audit import build_audit_entry
from app.services.signals import ClusterSignals


@dataclass(frozen=True)
class RootCauseOutcome:
    """Validated root-cause result plus its audit log entry."""

    root_cause_code: RootCauseCode
    confidence: float
    summary: str
    evidence_ids: list[str]
    source: str
    fallback_used: bool
    reason_code: str
    rule_hint_code: RootCauseCode
    audit_entry: AuditLog


def _validate_llm_payload(
    raw_json: str,
    alias_to_id: dict[str, Any],
) -> tuple[RootCauseHypothesisSchema | None, list[str], str | None]:
    """Validate raw LLM JSON against schema, enum, and cluster evidence aliases."""
    try:
        parsed_dict = json.loads(raw_json)
    except Exception:
        return None, [], "invalid_json"

    try:
        schema_obj = RootCauseHypothesisSchema.model_validate(parsed_dict)
    except ValidationError:
        return None, [], "schema_validation_failed"

    if schema_obj.root_cause_code not in set(RootCauseCode):
        return None, [], "invalid_enum"

    if len(schema_obj.summary) > MAX_SUMMARY_CHARS or not schema_obj.summary.strip():
        return None, [], "invalid_summary"

    mapped_ids: list[str] = []
    seen: set[str] = set()
    for alias in schema_obj.evidence_ids:
        if alias not in alias_to_id:
            return None, [], "unknown_evidence_id"
        real_id = str(alias_to_id[alias])
        if real_id not in seen:
            seen.add(real_id)
            mapped_ids.append(real_id)

    if not mapped_ids:
        return None, [], "empty_evidence"

    return schema_obj, mapped_ids, None


def generate_cluster_root_cause(
    *,
    cluster_id: Any,
    signals: ClusterSignals,
    samples: Sequence[ComplaintSample],
    adapter: LLMAdapter | None = None,
) -> RootCauseOutcome:
    """Compute root-cause hypothesis for one cluster without holding a DB transaction."""
    settings = get_settings()
    rule_hint = compute_rule_hint(signals, samples)
    system_prompt, user_prompt, alias_to_id = build_root_cause_prompts(
        signals=signals,
        samples=samples,
        rule_hint_code=rule_hint.root_cause_code,
    )
    input_hash = hashlib.sha256(
        f"{PROMPT_VERSION}\n{system_prompt}\n{user_prompt}".encode()
    ).hexdigest()

    chosen_code = rule_hint.root_cause_code
    chosen_conf = rule_hint.confidence
    chosen_summary = rule_hint.summary
    chosen_evidence = rule_hint.evidence_ids
    source = ClusterSource.RULES.value
    fallback_used = False
    reason_code = "rules_only"
    model_used = "rules"

    active_adapter = adapter
    if active_adapter is None:
        if not settings.LLM_ENABLED:
            reason_code = "llm_disabled"
        elif not settings.GEMINI_API_KEY:
            reason_code = "missing_api_key"
        elif not is_gemini_sdk_available():
            reason_code = "sdk_unavailable"
        else:
            active_adapter = GeminiClient(
                api_key=settings.GEMINI_API_KEY,
                model_name=settings.LLM_MODEL_NAME,
                timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
            )

    if active_adapter is not None:
        try:
            raw_output = active_adapter.generate_root_cause(system_prompt, user_prompt)
            validated, mapped_ids, err_reason = _validate_llm_payload(raw_output, alias_to_id)
            if validated is not None:
                chosen_code = validated.root_cause_code
                chosen_conf = float(validated.confidence)
                chosen_summary = validated.summary.strip()
                chosen_evidence = mapped_ids
                source = ClusterSource.LLM.value
                fallback_used = False
                reason_code = "llm_ok"
                model_used = settings.LLM_MODEL_NAME
            else:
                fallback_used = True
                reason_code = err_reason or "validation_failed"
        except TimeoutError:
            fallback_used = True
            reason_code = "llm_timeout"
        except Exception:
            fallback_used = True
            reason_code = "llm_error"

    audit_entry = build_audit_entry(
        actor_id=None,
        action="cluster.root_cause.generated",
        entity="clusters",
        entity_id=str(cluster_id),
        input_hash=input_hash,
        output_snapshot={
            "root_cause_code": chosen_code.value,
            "confidence": chosen_conf,
            "summary": chosen_summary,
            "evidence_ids": chosen_evidence,
            "source": source,
            "fallback_used": fallback_used,
            "reason_code": reason_code,
            "rule_hint_code": rule_hint.root_cause_code.value,
            "model_name": model_used,
            "prompt_version": PROMPT_VERSION,
        },
    )

    return RootCauseOutcome(
        root_cause_code=chosen_code,
        confidence=chosen_conf,
        summary=chosen_summary,
        evidence_ids=chosen_evidence,
        source=source,
        fallback_used=fallback_used,
        reason_code=reason_code,
        rule_hint_code=rule_hint.root_cause_code,
        audit_entry=audit_entry,
    )
