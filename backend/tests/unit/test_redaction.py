import csv
import re
from pathlib import Path

from app.services.redaction import redact_pii

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SYNTHETIC_CSV = _REPO_ROOT / "data" / "output" / "nivara_synthetic_v1.csv"
_GROUND_TRUTH_CSV = _REPO_ROOT / "data" / "output" / "ground_truth.csv"


def test_redact_phone_formats_and_hindi_digits() -> None:
    samples = [
        ("Call me on 9990012345 today.", "Call me on [PHONE] today."),
        ("Phone +91-99900-21677 please.", "Phone [PHONE] please."),
        ("Dial 09876543210 now.", "Dial [PHONE] now."),
        ("Number is 98000 62828.", "Number is [PHONE]."),
        ("संपर्क ९९९००२८४४२ करें।", "संपर्क [PHONE] करें।"),
    ]
    for raw, expected in samples:
        redacted, types = redact_pii(raw)
        assert redacted == expected
        assert "phone" in types


def test_redact_12_digit_id_without_phone_fragment() -> None:
    for raw in ["ID 9313 4908 7118.", "ID 931349087118.", "ID 9313-4908-7118."]:
        redacted, types = redact_pii(raw)
        assert redacted == "ID [ID]."
        assert types == ["id"]
        assert "[PHONE]" not in redacted
        assert not re.search(r"\d", redacted)


def test_redact_email_and_name_cues() -> None:
    text_en = "Issue in ward 3, my name is Rohan Sharma, email citizen508@example.org."
    redacted_en, types_en = redact_pii(text_en)
    assert redacted_en == "Issue in ward 3, my name is [NAME], email [EMAIL]."
    assert types_en == ["email", "name"]

    text_hi = "मेरा नाम सुरेश है, संपर्क 9990011223।"
    redacted_hi, types_hi = redact_pii(text_hi)
    assert redacted_hi == "मेरा नाम [NAME] है, संपर्क [PHONE]।"
    assert types_hi == ["name", "phone"]

    text_hinglish = "mera naam Priya hai, naam: Amit"
    redacted_hinglish, types_hinglish = redact_pii(text_hinglish)
    assert redacted_hinglish == "mera naam [NAME] hai, naam: [NAME]"
    assert types_hinglish == ["name"]


def test_text_without_pii_unchanged() -> None:
    clean = "वार्ड ७ में पिछले 4 दिन से पानी की सप्लाई बंद है।"
    redacted, types = redact_pii(clean)
    assert redacted == clean
    assert types == []


def test_redaction_is_idempotent() -> None:
    raw = "my name is Rohan, Phone +91-99900-21677, ID 9313 4908 7118, email a@b.org"
    once, types_once = redact_pii(raw)
    twice, types_twice = redact_pii(once)
    assert twice == once
    assert types_once == ["email", "id", "name", "phone"]
    assert types_twice == []


def test_ground_truth_fake_pii_recall() -> None:
    with _SYNTHETIC_CSV.open("r", encoding="utf-8", newline="") as f:
        text_by_ref = {row["complaint_ref"]: row["text"] for row in csv.DictReader(f)}

    totals = {"phone": 0, "id": 0, "email": 0, "name": 0}
    caught = {"phone": 0, "id": 0, "email": 0, "name": 0}

    with _GROUND_TRUTH_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            pii_str = row["fake_pii_types"].strip()
            if not pii_str:
                continue
            expected_types = [t.strip() for t in pii_str.split(";") if t.strip()]
            raw_text = text_by_ref[row["complaint_ref"]]
            redacted_text, found_types = redact_pii(raw_text)

            for ptype in expected_types:
                totals[ptype] += 1
                if ptype in found_types:
                    caught[ptype] += 1

            # Ensure no phone, id, or email digits/addresses remain
            assert not re.search(
                r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", redacted_text
            )
            norm_redacted = redacted_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            assert not re.search(r"\d{10,}", norm_redacted)

    recall = {k: caught[k] / totals[k] for k in totals if totals[k] > 0}
    assert recall["phone"] == 1.0
    assert recall["id"] == 1.0
    assert recall["email"] == 1.0
    assert recall["name"] == 1.0
