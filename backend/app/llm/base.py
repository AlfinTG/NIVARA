"""Base LLM adapter interface and output schema for root-cause hypotheses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.models.enums import RootCauseCode

MAX_SUMMARY_CHARS = 300


class RootCauseHypothesisSchema(BaseModel):
    """Constrained output schema for root-cause generation."""

    root_cause_code: RootCauseCode
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str = Field(..., min_length=1, max_length=MAX_SUMMARY_CHARS)
    evidence_ids: list[str] = Field(..., min_length=1)


@dataclass(frozen=True)
class ComplaintSample:
    """Redacted complaint record passed to rule hints and prompt builders."""

    id: Any
    text_redacted: str
    created_at: datetime


class LLMAdapter(Protocol):
    """Interface for structured root-cause generation backends."""

    def generate_root_cause(self, system_prompt: str, user_prompt: str) -> str:
        """Return raw JSON text matching RootCauseHypothesisSchema."""
        ...
