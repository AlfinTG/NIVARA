from app.models.enums import LanguageTag
from app.services.language import detect_language, normalize_text


def test_normalize_text() -> None:
    raw = "  WArd ७   mein  PAANI  nahi  aa  raha  "
    assert normalize_text(raw) == "ward 7 mein paani nahi aa raha"


def test_detect_language_examples() -> None:
    hi_text = "D2-B2-W02 में सड़क सफाई दो हफ्ते से अनियमित है। प्रतिदिन सफाई का अनुरोध है।"
    en_text = "Water supply in D1-B1-W02 has stopped completely for 3 days."
    hinglish_text = "D1-B1-W02 mein subah ki paani supply ek hafte se band padi hai."
    mixed_script = "D1-B1-W02 में water supply 3 days से band है।"

    assert detect_language(hi_text) == LanguageTag.HI
    assert detect_language(en_text) == LanguageTag.EN
    assert detect_language(hinglish_text) == LanguageTag.MIXED
    assert detect_language(mixed_script) == LanguageTag.MIXED


def test_detect_language_empty_and_digits_only() -> None:
    assert detect_language("") == LanguageTag.EN
    assert detect_language("   ") == LanguageTag.EN
    assert detect_language("12345 67890") == LanguageTag.EN
