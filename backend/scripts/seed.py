# ruff: noqa: E402
"""Database seed script for Nivara reference data.

Seeds:
- 9 root-cause taxonomy entries with bilingual labels and descriptions
- 3 core government departments
- 3 demo users (officer, supervisor, admin) with passwords hashed from DEMO_USER_PASSWORD
"""

import argparse
import sys
import uuid
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.enums import RootCauseCode, UserRole
from app.models.orm.reference import Department, RootCause
from app.models.orm.users import User

ROOT_CAUSES = [
    {
        "code": RootCauseCode.STAFF_SHORTAGE.value,
        "label": "Staff Shortage / कर्मचारियों की कमी",
        "description": "Inadequate deployment or vacancy of ground personnel causing failure.",
    },
    {
        "code": RootCauseCode.PROCESS_DELAY.value,
        "label": "Process Delay / प्रक्रियात्मक विलंब",
        "description": "Administrative bottlenecks or procedural pendency extending times.",
    },
    {
        "code": RootCauseCode.INFRA_FAULT.value,
        "label": "Infrastructure Fault / बुनियादी ढांचे की खराबी",
        "description": "Physical asset failure, equipment breakdown, or pipeline defect.",
    },
    {
        "code": RootCauseCode.RULE_CONFUSION.value,
        "label": "Rule Confusion / नियम या योजना भ्रम",
        "description": "Misunderstanding or ambiguity regarding scheme guidelines or rules.",
    },
    {
        "code": RootCauseCode.POOR_COMMUNICATION.value,
        "label": "Poor Communication / संवाद की कमी",
        "description": "Lack of citizen status updates, acknowledgment, or notifications.",
    },
    {
        "code": RootCauseCode.HANDOFF_LOOP.value,
        "label": "Handoff Loop / अंतर-विभागीय चक्कर",
        "description": "Grievances bounced between multiple departments without ownership.",
    },
    {
        "code": RootCauseCode.FIELD_VERIFICATION_GAP.value,
        "label": "Field Verification Gap / मैदानी सत्यापन में कमी",
        "description": "Grievance marked closed without physical inspection or on-site check.",
    },
    {
        "code": RootCauseCode.MATERIAL_SUPPLY_GAP.value,
        "label": "Material Supply Gap / सामग्री या आपूर्ति की कमी",
        "description": "Shortage or non-availability of essential consumables, parts, or supplies.",
    },
    {
        "code": RootCauseCode.OTHER_UNCLEAR.value,
        "label": "Other Unclear / अन्य या अस्पष्ट",
        "description": "Non-pattern or ambiguous complaints requiring manual officer review.",
    },
]

DEPARTMENTS = [
    {"name": "Water Supply"},
    {"name": "Sanitation and Solid Waste"},
    {"name": "Social Welfare pensions"},
]


def seed_data(reset: bool = False) -> None:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.DEMO_USER_PASSWORD:
        raise ValueError(
            "DEMO_USER_PASSWORD environment variable must be set to run the seed script."
        )

    connect_args = {}
    if settings.DATABASE_URL.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(settings.DATABASE_URL, connect_args=connect_args)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    hashed_pw = hash_password(settings.DEMO_USER_PASSWORD)
    db = session_factory()
    try:
        if reset:
            db.query(User).delete()
            db.query(Department).delete()
            db.query(RootCause).delete()
            db.commit()

        # 1. Root causes (idempotent)
        for rc in ROOT_CAUSES:
            existing = db.query(RootCause).filter(RootCause.code == rc["code"]).first()
            if not existing:
                db.add(
                    RootCause(
                        code=rc["code"],
                        label=rc["label"],
                        description=rc["description"],
                    )
                )

        # 2. Departments (idempotent)
        dept_map: dict[str, uuid.UUID] = {}
        for dept in DEPARTMENTS:
            existing_dept = db.query(Department).filter(Department.name == dept["name"]).first()
            if not existing_dept:
                new_dept = Department(name=dept["name"])
                db.add(new_dept)
                db.flush()
                dept_map[dept["name"]] = new_dept.id
            else:
                dept_map[dept["name"]] = existing_dept.id

        # 3. Demo Users (idempotent)
        # Placeholder district_scope is "Bhopal" (to be aligned with generator in Phase 2)
        demo_users = [
            {
                "email": "officer@nivara.gov.in",
                "role": UserRole.OFFICER.value,
                "district_scope": "Bhopal",
                "department_scope": None,
            },
            {
                "email": "supervisor@nivara.gov.in",
                "role": UserRole.SUPERVISOR.value,
                "district_scope": None,
                "department_scope": dept_map["Water Supply"],
            },
            {
                "email": "admin@nivara.gov.in",
                "role": UserRole.ADMIN.value,
                "district_scope": None,
                "department_scope": None,
            },
        ]

        for u in demo_users:
            existing_user = db.query(User).filter(User.email == u["email"]).first()
            if not existing_user:
                db.add(
                    User(
                        email=u["email"],
                        password_hash=hashed_pw,
                        role=u["role"],
                        district_scope=u["district_scope"],
                        department_scope=u["department_scope"],
                        is_active=True,
                    )
                )

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Nivara reference data")
    parser.add_argument("--reset", action="store_true", help="Reset existing reference data")
    args = parser.parse_args()
    seed_data(reset=args.reset)
