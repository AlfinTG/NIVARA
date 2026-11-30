"""Reference data definitions for Nivara synthetic data generator."""

from __future__ import annotations

import json
from pathlib import Path

DEPARTMENTS = [
    "Water Supply",
    "Sanitation and Solid Waste",
    "Social Welfare pensions",
]

CATEGORIES = [
    # Water Supply
    {"department": "Water Supply", "name": "No Water Supply", "standard_days": 2},
    {"department": "Water Supply", "name": "Pipe Leakage & Burst", "standard_days": 3},
    {"department": "Water Supply", "name": "Contaminated Water", "standard_days": 2},
    {"department": "Water Supply", "name": "Billing & Meter Issue", "standard_days": 7},
    # Sanitation and Solid Waste
    {
        "department": "Sanitation and Solid Waste",
        "name": "Garbage Collection Delay",
        "standard_days": 2,
    },
    {"department": "Sanitation and Solid Waste", "name": "Drainage Blockage", "standard_days": 4},
    {"department": "Sanitation and Solid Waste", "name": "Street Sweeping", "standard_days": 3},
    # Social Welfare pensions
    {
        "department": "Social Welfare pensions",
        "name": "Pension Not Credited",
        "standard_days": 15,
    },
    {
        "department": "Social Welfare pensions",
        "name": "Eligibility & Verification",
        "standard_days": 10,
    },
    {
        "department": "Social Welfare pensions",
        "name": "Application Status Inquiry",
        "standard_days": 7,
    },
]

DISTRICTS = [
    {"code": "D1", "name": "Bhopal"},
    {"code": "D2", "name": "Indore"},
    {"code": "D3", "name": "Jabalpur"},
    {"code": "D4", "name": "Gwalior"},
    {"code": "D5", "name": "Ujjain"},
]

BLOCKS_PER_DISTRICT = 3
WARDS_PER_BLOCK = 7


def build_reference_data() -> dict:
    blocks = []
    wards = []
    for dist in DISTRICTS:
        for b_idx in range(1, BLOCKS_PER_DISTRICT + 1):
            block_code = f"{dist['code']}-B{b_idx}"
            blocks.append(
                {
                    "code": block_code,
                    "district_code": dist["code"],
                    "district_name": dist["name"],
                }
            )
            for w_idx in range(1, WARDS_PER_BLOCK + 1):
                ward_code = f"{block_code}-W{w_idx:02d}"
                wards.append(
                    {
                        "code": ward_code,
                        "block_code": block_code,
                        "district_code": dist["code"],
                        "district_name": dist["name"],
                    }
                )

    return {
        "departments": [{"name": d} for d in DEPARTMENTS],
        "categories": CATEGORIES,
        "districts": DISTRICTS,
        "blocks": blocks,
        "wards": wards,
    }


def write_reference_data(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "reference_data.json"
    data = build_reference_data()
    out_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return out_path
