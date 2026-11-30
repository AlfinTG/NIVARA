"""Text normalization and language tagging service (hi, en, mixed)."""

from __future__ import annotations

import re
import unicodedata

from app.models.enums import LanguageTag

# Named thresholds for language classification (doc 05 §2.3)
DEVANAGARI_HIGH_THRESHOLD = 0.70
DEVANAGARI_MIXED_MIN_THRESHOLD = 0.20
ENGLISH_WORD_RATIO_THRESHOLD = 0.25

_HINDI_TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")
_ASCII_UPPER_RE = re.compile(r"[A-Z]+")
_WHITESPACE_RE = re.compile(r"\s+")

_REDACTION_TOKENS_RE = re.compile(r"\[(?:PHONE|ID|EMAIL|NAME)\]")
_CODE_TOKENS_RE = re.compile(r"\b[Dd]\d+-[Bb]\d+(?:-[Ww]\d+)?\b")
_DEVANAGARI_CHAR_RE = re.compile(r"[\u0900-\u097F]")
_ASCII_LETTER_RE = re.compile(r"[a-zA-Z]")
_ROMAN_WORD_RE = re.compile(r"\b[a-z]+\b")

_ENGLISH_WORDS = frozenset(
    {
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "in",
        "on",
        "at",
        "for",
        "to",
        "of",
        "and",
        "or",
        "not",
        "no",
        "has",
        "have",
        "had",
        "with",
        "this",
        "that",
        "from",
        "by",
        "my",
        "our",
        "your",
        "we",
        "they",
        "it",
        "please",
        "kindly",
        "water",
        "supply",
        "tap",
        "pipe",
        "leakage",
        "contaminated",
        "billing",
        "meter",
        "garbage",
        "waste",
        "collection",
        "drainage",
        "street",
        "sweeping",
        "pension",
        "application",
        "status",
        "verification",
        "complaint",
        "ticket",
        "closed",
        "reopened",
        "issue",
        "problem",
        "days",
        "day",
        "week",
        "weeks",
        "month",
        "ward",
        "block",
        "district",
    }
)

_HINGLISH_MARKERS = frozenset(
    {
        "mein",
        "me",
        "hai",
        "hain",
        "nahi",
        "nahin",
        "se",
        "ko",
        "ka",
        "ki",
        "ke",
        "paani",
        "pani",
        "bijli",
        "kachra",
        "naali",
        "nala",
        "sadak",
        "safai",
        "din",
        "hafte",
        "mahine",
        "raha",
        "rahi",
        "rahe",
        "kar",
        "karo",
        "karein",
        "karwayein",
        "hua",
        "hui",
        "bhi",
        "abhi",
        "bahut",
        "jaldi",
        "pichle",
        "pichli",
        "kya",
        "mera",
        "meri",
        "aaya",
        "aayi",
        "aa",
        "gaya",
        "gayi",
        "pehle",
        "baad",
        "bina",
        "phir",
        "kyunki",
        "wajah",
        "shikayat",
        "band",
        "padi",
        "khata",
        "khate",
        "paisa",
        "paise",
        "gaon",
        "gali",
    }
)


def normalize_text(text: str) -> str:
    """Normalize text: Unicode NFC, Hindi digits to ASCII, whitespace cleanup,
    and lowercasing for English/ASCII letters only (Devanagari kept as is)."""
    if not text:
        return ""
    nfc = unicodedata.normalize("NFC", text)
    digits_norm = nfc.translate(_HINDI_TO_ASCII)
    ascii_lower = _ASCII_UPPER_RE.sub(lambda m: m.group(0).lower(), digits_norm)
    return _WHITESPACE_RE.sub(" ", ascii_lower).strip()


def detect_language(text: str) -> LanguageTag:
    """Tag text as 'hi', 'en', or 'mixed' using Devanagari ratio and English word check.

    Roman-script Hinglish is tagged as 'mixed'. Empty or digits-only text defaults to 'en'.
    """
    cleaned = _REDACTION_TOKENS_RE.sub(" ", text)
    cleaned = _CODE_TOKENS_RE.sub(" ", cleaned)
    normalized = normalize_text(cleaned)

    dev_count = len(_DEVANAGARI_CHAR_RE.findall(normalized))
    ascii_count = len(_ASCII_LETTER_RE.findall(normalized))
    total_alpha = dev_count + ascii_count

    if total_alpha == 0:
        return LanguageTag.EN

    dev_ratio = dev_count / total_alpha

    if dev_ratio >= DEVANAGARI_HIGH_THRESHOLD:
        return LanguageTag.HI

    if dev_ratio >= DEVANAGARI_MIXED_MIN_THRESHOLD:
        return LanguageTag.MIXED

    # Primarily Roman script: distinguish English vs Hinglish
    words = _ROMAN_WORD_RE.findall(normalized)
    if not words:
        return LanguageTag.EN

    if any(w in _HINGLISH_MARKERS for w in words):
        return LanguageTag.MIXED

    en_hits = sum(1 for w in words if w in _ENGLISH_WORDS)
    en_ratio = en_hits / len(words)
    if en_ratio >= ENGLISH_WORD_RATIO_THRESHOLD:
        return LanguageTag.EN

    return LanguageTag.MIXED
