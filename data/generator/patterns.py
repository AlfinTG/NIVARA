"""Planted pattern definitions, background generation, and fake PII injection."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from data.generator import templates_en, templates_hi, templates_hinglish
from data.generator.reference import CATEGORIES, DISTRICTS, build_reference_data

DEFAULT_END_DATE = datetime(2026, 11, 1, 18, 0, 0, tzinfo=UTC)
TIME_SPAN_DAYS = 365
# E1 date D: 12 weeks before end date (satisfies "at least 10 weeks before end")
E1_DATE_D = DEFAULT_END_DATE - timedelta(weeks=12)

DURATIONS = {
    "en": ["2 days", "3 days", "4 days", "one week", "10 days", "two weeks"],
    "hi": ["2 दिन", "3 दिन", "4 दिन", "एक हफ्ते", "10 दिन", "दो हफ्ते"],
    "mixed": ["2 din", "3 din", "4 din", "ek hafte", "10 din", "do hafte"],
}

# Exact language targets: 45% Hindi, 35% English, 20% mixed Hinglish
LANGUAGE_WEIGHTS = [("hi", 0.45), ("en", 0.35), ("mixed", 0.20)]

# Fake PII templates (clearly invented, never real people)
FAKE_PHONES_ASCII = [
    "99900{d5}",
    "+91-99900-{d5}",
    "98000 {d5}",
]
DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")
FAKE_NAMES_EN = ["my name is Rohan", "my name is Anita", "my name is Vikram"]
FAKE_NAMES_HI = ["मेरा नाम सुरेश है", "मेरा नाम कविता है", "मेरा नाम राजेश है"]
FAKE_NAMES_MIXED = ["mera naam Rohan hai", "mera naam Priya hai", "mera naam Amit hai"]


def _pick_language(rng: random.Random) -> str:
    r = rng.random()
    if r < 0.45:
        return "hi"
    if r < 0.80:
        return "en"
    return "mixed"


def _add_text_noise(rng: random.Random, text: str, lang: str) -> str:
    """Apply minor realistic phrasing/punctuation variation without introducing PII."""
    roll = rng.random()
    if roll < 0.15 and text.endswith("."):
        return text[:-1]
    if roll < 0.25 and lang == "en":
        return text.replace("Please ", "Kindly ")
    if roll < 0.35 and lang == "mixed":
        return text.replace("Please ", "Plz ")
    return text


def inject_fake_pii(rng: random.Random, text: str, lang: str) -> tuple[str, str]:
    """Inject 1 or 2 fake PII items into ~8% of complaints and return (text, tag_str)."""
    if rng.random() >= 0.08:
        return text, ""

    types: list[str] = []
    snippets: list[str] = []

    # Choose 1 primary type, occasionally a 2nd type
    candidates = ["phone", "id", "email", "name"]
    chosen = [rng.choice(candidates)]
    if rng.random() < 0.20:
        second = rng.choice([c for c in candidates if c != chosen[0]])
        chosen.append(second)

    for ptype in sorted(chosen):
        types.append(ptype)
        if ptype == "phone":
            d5 = f"{rng.randint(10000, 99999)}"
            if lang == "hi" and rng.random() < 0.6:
                num = f"99900{d5}".translate(DEVANAGARI_DIGITS)
                snippets.append(f"संपर्क {num}")
            else:
                fmt = rng.choice(FAKE_PHONES_ASCII).format(d5=d5)
                snippets.append(f"Contact {fmt}" if lang == "en" else f"Phone {fmt}")
        elif ptype == "id":
            p1 = rng.randint(9000, 9999)
            p2 = rng.randint(1000, 9999)
            p3 = rng.randint(1000, 9999)
            id_str = f"{p1} {p2} {p3}"
            snippets.append(f"ID {id_str}")
        elif ptype == "email":
            user = f"citizen{rng.randint(10, 999)}"
            domain = rng.choice(["example.com", "example.org"])
            snippets.append(f"email {user}@{domain}")
        elif ptype == "name":
            if lang == "hi":
                snippets.append(rng.choice(FAKE_NAMES_HI))
            elif lang == "mixed":
                snippets.append(rng.choice(FAKE_NAMES_MIXED))
            else:
                snippets.append(rng.choice(FAKE_NAMES_EN))

    suffix = " (" + ", ".join(snippets) + ")."
    return f"{text.rstrip('.।')} {suffix}", ";".join(types)


def _format_template(
    rng: random.Random,
    pattern_or_cat: str,
    is_pattern: bool,
    lang: str,
    ward: str,
    block: str,
    district: str,
    service: str,
) -> str:
    mod = {
        "en": templates_en,
        "hi": templates_hi,
        "mixed": templates_hinglish,
    }[lang]
    pool = (
        mod.PATTERN_TEMPLATES[pattern_or_cat]
        if is_pattern
        else mod.BACKGROUND_TEMPLATES[pattern_or_cat]
    )
    tmpl = rng.choice(pool)
    duration = rng.choice(DURATIONS[lang])
    text = tmpl.format(
        ward=ward,
        block=block,
        district=district,
        duration=duration,
        service=service,
    )
    return _add_text_noise(rng, text, lang)


def _iso(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _weekday_biased_dt(
    rng: random.Random, start_dt: datetime, end_dt: datetime
) -> datetime:
    """Sample a timestamp with higher volume on Mon-Fri than Sat-Sun."""
    span_seconds = int((end_dt - start_dt).total_seconds())
    for _ in range(10):
        candidate = start_dt + timedelta(seconds=rng.randint(0, max(1, span_seconds)))
        if candidate.weekday() < 5 or rng.random() < 0.35:
            return candidate
    return start_dt + timedelta(seconds=rng.randint(0, max(1, span_seconds)))


def generate_all_rows(
    seed: int, n_total: int, end_date: datetime = DEFAULT_END_DATE
) -> tuple[list[dict], list[dict], dict]:
    """Generate main CSV rows, ground_truth rows, and metadata summary."""
    rng = random.Random(seed)
    ref = build_reference_data()
    wards = ref["wards"]
    ward_lookup = {w["code"]: w for w in wards}
    cat_lookup = {c["name"]: c for c in CATEGORIES}
    start_date = end_date - timedelta(days=TIME_SPAN_DAYS)
    e1_date = end_date - timedelta(weeks=12)

    # 60% background, 40% planted
    n_bg = round(n_total * 0.60)
    n_planted = n_total - n_bg

    # Proportional split of planted patterns
    weights = {
        "P1": 0.14,
        "P2": 0.14,
        "P3": 0.14,
        "P4": 0.14,
        "P5": 0.125,
        "P7": 0.125,
        "P8": 0.065,
        "P9": 0.125,
    }
    counts = {k: int(n_planted * w) for k, w in weights.items()}
    counts["P1"] += n_planted - sum(counts.values())

    main_rows: list[dict] = []
    gt_rows: list[dict] = []
    pattern_counts: dict[str, int] = {k: 0 for k in [*counts.keys(), "background"]}
    lang_counts: dict[str, int] = {"hi": 0, "en": 0, "mixed": 0}
    pii_count = 0

    row_seq = 1

    def add_row(
        *,
        pattern_key: str,
        department: str,
        category: str,
        ward_code: str,
        created_at: datetime,
        closed_at: datetime | None,
        status: str,
        reopen_count: int,
        citizen_feedback: int | None,
        true_cluster_id: str,
        true_root_cause: str,
        is_planted_repeat: bool,
        is_pattern_tmpl: bool,
    ) -> None:
        nonlocal row_seq, pii_count
        w_info = ward_lookup[ward_code]
        lang = _pick_language(rng)
        lang_counts[lang] += 1

        raw_text = _format_template(
            rng=rng,
            pattern_or_cat=pattern_key if is_pattern_tmpl else category,
            is_pattern=is_pattern_tmpl,
            lang=lang,
            ward=ward_code,
            block=w_info["block_code"],
            district=w_info["district_name"],
            service=category,
        )
        final_text, pii_tags = inject_fake_pii(rng, raw_text, lang)
        if pii_tags:
            pii_count += 1

        ref_id = f"NIV-{seed}-{row_seq:06d}"
        row_seq += 1

        main_rows.append(
            {
                "complaint_ref": ref_id,
                "department": department,
                "category": category,
                "text": final_text,
                "district": w_info["district_name"],
                "block": w_info["block_code"],
                "ward": ward_code,
                "created_at": _iso(created_at),
                "closed_at": _iso(closed_at),
                "status": status,
                "reopen_count": str(reopen_count),
                "citizen_feedback": str(citizen_feedback) if citizen_feedback is not None else "",
            }
        )
        gt_rows.append(
            {
                "complaint_ref": ref_id,
                "true_cluster_id": true_cluster_id,
                "true_root_cause": true_root_cause,
                "true_category": category,
                "is_planted_repeat": "true" if is_planted_repeat else "false",
                "fake_pii_types": pii_tags,
            }
        )
        pattern_counts[pattern_key if is_pattern_tmpl else "background"] += 1

    # --- P1: Water supply stops in 2 wards of D1-B1, fast-close-return + E1 drop after D ---
    n_p1 = counts["P1"]
    # Before D spans 40 weeks, after D spans 12 weeks; ~60% drop in weekly rate after D
    # Rate ratio: post_rate = 0.4 * pre_rate -> post_count / pre_count = (12 * 0.4) / 40 = 0.12
    n_p1_after = max(1, round(n_p1 * 0.11))
    n_p1_before = n_p1 - n_p1_after
    p1_wards = ["D1-B1-W01", "D1-B1-W02"]

    for i in range(n_p1_before):
        ward_code = p1_wards[i % 2]
        # Chain every 14-18 days, or distributed across 40 weeks
        created = _weekday_biased_dt(rng, start_date, e1_date - timedelta(days=3))
        closed = created + timedelta(hours=rng.randint(24, 52))  # ~2 days
        fb = rng.choice([1, 2]) if rng.random() < 0.35 else None
        add_row(
            pattern_key="P1",
            department="Water Supply",
            category="No Water Supply",
            ward_code=ward_code,
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P1",
            true_root_cause="INFRA_FAULT",
            is_planted_repeat=(i >= 2),  # chain repeats after initial
            is_pattern_tmpl=True,
        )

    for i in range(n_p1_after):
        ward_code = p1_wards[i % 2]
        created = _weekday_biased_dt(rng, e1_date + timedelta(days=1), end_date - timedelta(days=6))
        # Fast-close-return stops after D: normal/longer close time, not planted repeat
        closed = created + timedelta(days=rng.randint(4, 7))
        fb = rng.choice([3, 4, 5]) if rng.random() < 0.35 else None
        add_row(
            pattern_key="P1",
            department="Water Supply",
            category="No Water Supply",
            ward_code=ward_code,
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P1",
            true_root_cause="INFRA_FAULT",
            is_planted_repeat=False,
            is_pattern_tmpl=True,
        )

    # --- P2: Pension not credited in D2-B1, long close times, many reopens ---
    p2_wards = [w["code"] for w in wards if w["block_code"] == "D2-B1"]
    for i in range(counts["P2"]):
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=30))
        reopens = rng.choice([1, 1, 2, 3])
        is_closed = rng.random() < 0.65
        closed = created + timedelta(days=rng.randint(20, 42)) if is_closed else None
        status = "closed" if is_closed else "reopened"
        fb = rng.choice([1, 2]) if is_closed and rng.random() < 0.33 else None
        add_row(
            pattern_key="P2",
            department="Social Welfare pensions",
            category="Pension Not Credited",
            ward_code=p2_wards[i % len(p2_wards)],
            created_at=created,
            closed_at=closed,
            status=status,
            reopen_count=reopens,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P2",
            true_root_cause="PROCESS_DELAY",
            is_planted_repeat=(i % 3 != 0),
            is_pattern_tmpl=True,
        )

    # --- P3: Garbage not collected in D3-B1-W03, steady repeats ---
    for i in range(counts["P3"]):
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=5))
        closed = created + timedelta(days=rng.randint(2, 5))
        fb = rng.choice([1, 2, 3]) if rng.random() < 0.33 else None
        add_row(
            pattern_key="P3",
            department="Sanitation and Solid Waste",
            category="Garbage Collection Delay",
            ward_code="D3-B1-W03",
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P3",
            true_root_cause="STAFF_SHORTAGE",
            is_planted_repeat=(i >= 1),
            is_pattern_tmpl=True,
        )

    # --- P4: Scheme eligibility confusion across D4 (Gwalior), first-time complaints ---
    p4_wards = [w["code"] for w in wards if w["district_code"] == "D4"]
    for i in range(counts["P4"]):
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=12))
        closed = created + timedelta(days=rng.randint(4, 10))
        fb = rng.choice([2, 3, 4]) if rng.random() < 0.33 else None
        add_row(
            pattern_key="P4",
            department="Social Welfare pensions",
            category="Eligibility & Verification",
            ward_code=p4_wards[i % len(p4_wards)],
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P4",
            true_root_cause="RULE_CONFUSION",
            is_planted_repeat=False,
            is_pattern_tmpl=True,
        )

    # --- P5: Status complaints: no update received in D1-B2-W04, low feedback ---
    for i in range(counts["P5"]):
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=10))
        is_closed = rng.random() < 0.70
        closed = created + timedelta(days=rng.randint(6, 14)) if is_closed else None
        status = "closed" if is_closed else "open"
        fb = rng.choice([1, 1, 2]) if is_closed and rng.random() < 0.45 else None
        add_row(
            pattern_key="P5",
            department="Social Welfare pensions",
            category="Application Status Inquiry",
            ward_code="D1-B2-W04",
            created_at=created,
            closed_at=closed,
            status=status,
            reopen_count=0,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P5",
            true_root_cause="POOR_COMMUNICATION",
            is_planted_repeat=(i % 4 == 0),
            is_pattern_tmpl=True,
        )

    # --- P7: Closed without a visit in D2-B2-W02, very short close time, high reopen ---
    for i in range(counts["P7"]):
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=5))
        reopens = rng.choice([1, 1, 2])
        is_closed = rng.random() < 0.55
        # Very short close time (4 to 16 hours)
        closed = created + timedelta(hours=rng.randint(4, 16)) if is_closed else None
        status = "closed" if is_closed else "reopened"
        fb = rng.choice([1, 1, 2]) if is_closed and rng.random() < 0.45 else None
        add_row(
            pattern_key="P7",
            department="Sanitation and Solid Waste",
            category="Drainage Blockage",
            ward_code="D2-B2-W02",
            created_at=created,
            closed_at=closed,
            status=status,
            reopen_count=reopens,
            citizen_feedback=fb,
            true_cluster_id="CLUSTER_P7",
            true_root_cause="FIELD_VERIFICATION_GAP",
            is_planted_repeat=(i % 3 != 0),
            is_pattern_tmpl=True,
        )

    # --- P8: Spike in D5-B1-W05 over 2 weeks, INFRA_FAULT ---
    # Low steady baseline over first 44 weeks (~50% of P8), then 2-week spike in weeks 45-46
    n_p8 = counts["P8"]
    n_p8_spike = max(10, round(n_p8 * 0.55))
    n_p8_base = n_p8 - n_p8_spike
    spike_start = start_date + timedelta(weeks=32)
    spike_end = spike_start + timedelta(weeks=2)

    for _ in range(n_p8_base):
        created = _weekday_biased_dt(rng, start_date, spike_start - timedelta(days=1))
        closed = created + timedelta(days=rng.randint(2, 4))
        add_row(
            pattern_key="P8",
            department="Water Supply",
            category="Pipe Leakage & Burst",
            ward_code="D5-B1-W05",
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=rng.choice([2, 3, 4]) if rng.random() < 0.33 else None,
            true_cluster_id="CLUSTER_P8",
            true_root_cause="INFRA_FAULT",
            is_planted_repeat=False,
            is_pattern_tmpl=True,
        )

    for _ in range(n_p8_spike):
        created = _weekday_biased_dt(rng, spike_start, spike_end)
        closed = created + timedelta(days=rng.randint(2, 5))
        add_row(
            pattern_key="P8",
            department="Water Supply",
            category="Pipe Leakage & Burst",
            ward_code="D5-B1-W05",
            created_at=created,
            closed_at=closed,
            status="closed",
            reopen_count=0,
            citizen_feedback=rng.choice([1, 2, 3]) if rng.random() < 0.33 else None,
            true_cluster_id="CLUSTER_P8",
            true_root_cause="INFRA_FAULT",
            is_planted_repeat=False,
            is_pattern_tmpl=True,
        )

    # --- P9: Vague noisy complaints, OTHER_UNCLEAR ---
    for _ in range(counts["P9"]):
        cat_info = rng.choice(CATEGORIES)
        ward_info = rng.choice(wards)
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=2))
        is_closed = rng.random() < 0.80
        closed = created + timedelta(days=rng.randint(2, 10)) if is_closed else None
        status = "closed" if is_closed else "open"
        add_row(
            pattern_key="P9",
            department=cat_info["department"],
            category=cat_info["name"],
            ward_code=ward_info["code"],
            created_at=created,
            closed_at=closed,
            status=status,
            reopen_count=0,
            citizen_feedback=rng.choice([2, 3, 4]) if is_closed and rng.random() < 0.33 else None,
            true_cluster_id="",
            true_root_cause="OTHER_UNCLEAR",
            is_planted_repeat=False,
            is_pattern_tmpl=True,
        )

    # --- Background (~60%) ---
    for _ in range(n_bg):
        cat_info = rng.choice(CATEGORIES)
        ward_info = rng.choice(wards)
        created = _weekday_biased_dt(rng, start_date, end_date - timedelta(days=1))
        std_days = cat_info["standard_days"]

        roll = rng.random()
        if roll < 0.15:
            status = "open"
            reopens = 0
            closed = None
        elif roll < 0.25:
            status = "reopened"
            reopens = rng.choice([1, 2])
            closed = None
        else:
            status = "closed"
            reopens = 1 if rng.random() < 0.08 else 0
            # Skewed close time around service standard
            close_days = max(0.5, rng.gammavariate(2.0, std_days / 2.0))
            closed = created + timedelta(days=close_days)

        fb = rng.choice([2, 3, 4, 4, 5]) if status == "closed" and rng.random() < 0.33 else None
        add_row(
            pattern_key="background",
            department=cat_info["department"],
            category=cat_info["name"],
            ward_code=ward_info["code"],
            created_at=created,
            closed_at=closed,
            status=status,
            reopen_count=reopens,
            citizen_feedback=fb,
            true_cluster_id="",
            true_root_cause="",
            is_planted_repeat=False,
            is_pattern_tmpl=False,
        )

    # Sort deterministically by created_at then complaint_ref
    paired = sorted(
        zip(main_rows, gt_rows, strict=True),
        key=lambda pair: (pair[0]["created_at"], pair[0]["complaint_ref"]),
    )
    sorted_main = [p[0] for p in paired]
    sorted_gt = [p[1] for p in paired]

    meta = {
        "seed": seed,
        "end_date": _iso(end_date),
        "e1_date_d": _iso(e1_date),
        "p1_location": {
            "department": "Water Supply",
            "category": "No Water Supply",
            "district": "Bhopal",
            "block": "D1-B1",
            "wards": list(p1_wards),
        },
        "p8_spike_start": _iso(spike_start),
        "p8_spike_end": _iso(spike_end),
        "total_rows": len(sorted_main),
        "pattern_counts": pattern_counts,
        "language_counts": lang_counts,
        "fake_pii_count": pii_count,
        "districts": [d["name"] for d in DISTRICTS],
        "categories": [c["name"] for c in CATEGORIES],
        "cat_standards": {k: v["standard_days"] for k, v in cat_lookup.items()},
    }
    return sorted_main, sorted_gt, meta
