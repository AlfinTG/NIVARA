"""Google GenAI (Gemini) structured-output client."""

from __future__ import annotations

from app.llm.base import RootCauseHypothesisSchema

GEMINI_TEMPERATURE = 0.0


class GeminiClient:
    """Structured-output Gemini adapter using the official google-genai SDK."""

    def __init__(self, *, api_key: str, model_name: str, timeout_seconds: int) -> None:
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    def generate_root_cause(self, system_prompt: str, user_prompt: str) -> str:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=self.timeout_seconds * 1000),
        )
        response = client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=GEMINI_TEMPERATURE,
                response_mime_type="application/json",
                response_schema=RootCauseHypothesisSchema,
            ),
        )
        return response.text or ""


def is_gemini_sdk_available() -> bool:
    """Return True if google-genai SDK is installed."""
    try:
        from google import genai  # noqa: F401

        return True
    except Exception:
        return False
