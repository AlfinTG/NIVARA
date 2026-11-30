"""Pure PII redaction service.

Redacts phone numbers, 12-digit IDs / long digit strings, emails, and
cue-based personal names before complaint text is stored or sent to any model.

Known limitation (per doc 05 §2.2 and doc 08 §4):
Names in free text are caught only when preceded by an explicit name cue
(such as "my name is", "mera naam", "मेरा नाम", "naam:"). Uncued names in
free text are not redacted.
"""

from __future__ import annotations

import re

PII_TOKEN_PHONE = "[PHONE]"
PII_TOKEN_ID = "[ID]"
PII_TOKEN_EMAIL = "[EMAIL]"
PII_TOKEN_NAME = "[NAME]"

# 1-to-1 Devanagari digit to ASCII digit translation (preserves string indices)
_HINDI_TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")

# Ordered patterns: 12-digit IDs MUST be matched before 10-digit phones so an ID
# never leaves a phone-looking fragment.
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_PHONE_PLUS91_RE = re.compile(
    r"(?<!\d)\+91[\s-]?(?:\d{5}[\s-]?\d{5}|\d{10})(?!\d)"
)

_ID_12_DIGIT_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")

_PHONE_ZERO_PREFIX_RE = re.compile(
    r"(?<!\d)0[\s-]?(?:\d{5}[\s-]?\d{5}|\d{10})(?!\d)"
)

_ID_LONG_DIGITS_RE = re.compile(r"(?<!\d)\d{11,}(?!\d)")

_PHONE_10_DIGIT_RE = re.compile(
    r"(?<!\d)(?:\d{5}[\s-]?\d{5}|\d{3}[\s-]?\d{3}[\s-]?\d{4}|\d{10})(?!\d)"
)

# Name cues in English, Hinglish, and Hindi.
# Captures the cue in group 1 and the candidate name span in group 2.
_NAME_CUE_RE = re.compile(
    r"("
    r"\bmy\s+name\s+is\b"
    r"|\bname\s*(?:is|:|-)\s*"
    r"|\bmera\s+naam\b"
    r"|\bnaam\s*(?::|-)\s*"
    r"|मेरा\s+नाम"
    r"|नाम\s*(?::|-)\s*"
    r")"
    r"\s*([^\n.,।;!?)]+)",
    re.IGNORECASE,
)

_NAME_STOP_WORDS = frozenset(
    {
        "है",
        "हैं",
        "था",
        "थी",
        "hai",
        "hain",
        "is",
        "am",
        "was",
        "and",
        "aur",
        "from",
        "se",
        "phone",
        "contact",
        "email",
        "id",
        "संपर्क",
    }
)

_MAX_NAME_WORDS = 3
_WORD_RE = re.compile(r"\S+")
_TOKEN_RE = re.compile(r"^\[(?:PHONE|ID|EMAIL|NAME)\]$")


def _extract_name_span(normalized: str, match: re.Match[str]) -> tuple[int, int] | None:
    """Return (start, end) of the name words following a cue, or None if empty."""
    tail_start = match.start(2)
    tail = match.group(2)

    words = list(_WORD_RE.finditer(tail))
    if not words:
        return None

    chosen_end: int | None = None
    count = 0
    for w in words:
        word_text = w.group(0)
        if _TOKEN_RE.match(word_text):
            break
        if word_text.lower() in _NAME_STOP_WORDS:
            break
        chosen_end = tail_start + w.end()
        count += 1
        if count >= _MAX_NAME_WORDS:
            break

    if chosen_end is None:
        return None
    return tail_start + words[0].start(), chosen_end


def _overlaps(start: int, end: int, spans: list[tuple[int, int, str, str]]) -> bool:
    return any(not (end <= s or start >= e) for s, e, _, _ in spans)


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Redact PII from complaint text without I/O or logging.

    Returns (redacted_text, found_pii_types) where found_pii_types is a sorted
    list of unique PII categories detected among: "phone", "id", "email", "name".
    """
    if not text:
        return text, []

    normalized = text.translate(_HINDI_TO_ASCII)
    spans: list[tuple[int, int, str, str]] = []

    ordered_patterns: list[tuple[re.Pattern[str], str, str]] = [
        (_EMAIL_RE, PII_TOKEN_EMAIL, "email"),
        (_PHONE_PLUS91_RE, PII_TOKEN_PHONE, "phone"),
        (_ID_12_DIGIT_RE, PII_TOKEN_ID, "id"),
        (_PHONE_ZERO_PREFIX_RE, PII_TOKEN_PHONE, "phone"),
        (_ID_LONG_DIGITS_RE, PII_TOKEN_ID, "id"),
        (_PHONE_10_DIGIT_RE, PII_TOKEN_PHONE, "phone"),
    ]

    for pattern, token, pii_type in ordered_patterns:
        for m in pattern.finditer(normalized):
            s, e = m.start(), m.end()
            if not _overlaps(s, e, spans):
                spans.append((s, e, token, pii_type))

    for m in _NAME_CUE_RE.finditer(normalized):
        name_span = _extract_name_span(normalized, m)
        if name_span is not None:
            s, e = name_span
            if not _overlaps(s, e, spans):
                spans.append((s, e, PII_TOKEN_NAME, "name"))

    if not spans:
        return text, []

    spans.sort(key=lambda item: item[0])
    parts: list[str] = []
    cursor = 0
    found_types: set[str] = set()
    for s, e, token, pii_type in spans:
        parts.append(text[cursor:s])
        parts.append(token)
        found_types.add(pii_type)
        cursor = e
    parts.append(text[cursor:])

    return "".join(parts), sorted(found_types)
