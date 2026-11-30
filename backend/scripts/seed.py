# ruff: noqa: E402
"""Database seed script for Nivara reference data and optional sample ingest.

Seeds:
- 9 root-cause taxonomy entries with bilingual labels and descriptions
- Departments, categories, and service standards from data/output/reference_data.json
- 3 demo users (officer, supervisor, admin) with passwords hashed from DEMO_USER_PASSWORD
- Optional (--load-sample): loads data/output/nivara_synthetic_v1.csv through the ingest service
"""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import hash_password
from app.models.enums import ClusterStatus, InterventionStatus, RootCauseCode, UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog, PipelineRun
from app.models.orm.reference import Category, Department, RootCause, ServiceStandard
from app.models.orm.users import User
from app.models.orm.workflow import Alert, Intervention, Review
from app.models.schemas.ingest import IngestReport
from app.services.audit import build_audit_entry
from app.services.ingest import ingest_csv_bytes
from app.services.interventions import measure_before_after_repeat_rates
from app.services.pipeline import run_pipeline
from app.services.signals import SignalComplaintInput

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

_DATA_OUTPUT_DIR = backend_dir.parent / "data" / "output"
_REFERENCE_DATA_PATH = _DATA_OUTPUT_DIR / "reference_data.json"
_SAMPLE_CSV_PATH = _DATA_OUTPUT_DIR / "nivara_synthetic_v1.csv"
_GROUND_TRUTH_META_PATH = _DATA_OUTPUT_DIR / "ground_truth_meta.json"


def _create_demo_intervention(db, *, meta_path: Path, window_weeks: int) -> None:
    """Create the synthetic E1 demo intervention if p1_location is present and unambiguous."""
    from datetime import datetime

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    date_d_str = meta.get("e1_date_d")
    p1_loc = meta.get("p1_location")
    if not p1_loc:
        print(
            "Skipping --demo-intervention: ground_truth_meta.json lacks p1_location "
            "(not guessing)."
        )
        return
    if not date_d_str:
        print("Skipping --demo-intervention: ground_truth_meta.json lacks e1_date_d.")
        return

    date_d = datetime.fromisoformat(date_d_str)
    dept_name = p1_loc.get("department")
    cat_name = p1_loc.get("category")
    dept = db.query(Department).filter(Department.name == dept_name).first()
    if dept is None:
        print(f"Skipping --demo-intervention: department {dept_name!r} not found.")
        return
    cat = (
        db.query(Category)
        .filter(Category.department_id == dept.id, Category.name == cat_name)
        .first()
    )
    if cat is None:
        print(f"Skipping --demo-intervention: category {cat_name!r} not found.")
        return

    candidates_q = db.query(Cluster).filter(
        Cluster.department_id == dept.id, Cluster.category_id == cat.id
    )
    if p1_loc.get("ward"):
        candidates_q = candidates_q.filter(Cluster.ward == p1_loc["ward"])
    elif p1_loc.get("block"):
        candidates_q = candidates_q.filter(Cluster.block == p1_loc["block"])
    elif p1_loc.get("district"):
        candidates_q = candidates_q.filter(Cluster.district == p1_loc["district"])

    candidates = candidates_q.order_by(Cluster.size.desc()).all()
    if not candidates:
        print("Skipping --demo-intervention: no cluster matched P1 location.")
        return
    if len(candidates) > 1 and candidates[0].size == candidates[1].size:
        print("Skipping --demo-intervention: ambiguous tie among largest matching clusters.")
        return

    target = candidates[0]
    cluster_complaints = db.query(Complaint).filter(Complaint.cluster_id == target.id).all()
    sig_inputs = [
        SignalComplaintInput(
            id=c.id,
            cluster_id=c.cluster_id,
            category_id=c.category_id,
            created_at=c.created_at,
            closed_at=c.closed_at,
            reopen_count=c.reopen_count,
        )
        for c in cluster_complaints
    ]
    is_repeat_map = {c.id: c.is_repeat for c in cluster_complaints}
    rates = measure_before_after_repeat_rates(
        sig_inputs,
        is_repeat_map,
        intervention_date=date_d,
        window_weeks=window_weeks,
    )

    existing = db.query(Intervention).filter(Intervention.cluster_id == target.id).first()
    if existing is not None:
        if (
            existing.baseline_window_count is None
            or existing.post_window_count is None
        ):
            existing.baseline_window_count = rates.baseline_count
            existing.post_window_count = rates.post_count
            if target.status in (ClusterStatus.NEW.value, ClusterStatus.REVIEWED.value):
                target.status = ClusterStatus.ACTIONED.value
            db.commit()
            print(
                f"Demo intervention backfilled: cluster_id={target.id}, "
                f"baseline_repeat_rate={existing.baseline_repeat_rate} (n={rates.baseline_count}), "
                f"post_repeat_rate={existing.post_repeat_rate} (n={rates.post_count})"
            )
        else:
            print("Demo intervention already exists for P1 cluster (idempotent skip).")
        return

    supervisor = db.query(User).filter(User.email == "supervisor@nivara.gov.in").first()
    if supervisor is None:
        print("Skipping --demo-intervention: supervisor user not found.")
        return

    intervention = Intervention(
        cluster_id=target.id,
        action_text=(
            "[Synthetic] Inspect and repair recurring water supply line fault "
            "(INFRA_FAULT template)."
        ),
        owner_role="Water Supply Executive Engineer",
        status=InterventionStatus.DONE.value,
        created_by=supervisor.id,
        created_at=date_d,
        closed_at=date_d,
        baseline_repeat_rate=rates.baseline_repeat_rate,
        post_repeat_rate=rates.post_repeat_rate,
        baseline_window_count=rates.baseline_count,
        post_window_count=rates.post_count,
    )
    if target.status in (ClusterStatus.NEW.value, ClusterStatus.REVIEWED.value):
        target.status = ClusterStatus.ACTIONED.value
    db.add(intervention)
    db.flush()
    db.add(
        build_audit_entry(
            actor_id=None,
            action="intervention.created",
            entity="interventions",
            entity_id=str(intervention.id),
            output_snapshot={
                "cluster_id": str(target.id),
                "status": intervention.status,
                "baseline_repeat_rate": rates.baseline_repeat_rate,
                "post_repeat_rate": rates.post_repeat_rate,
                "baseline_window_count": rates.baseline_count,
                "post_window_count": rates.post_count,
            },
        )
    )
    db.commit()
    print(
        f"Demo intervention created: cluster_id={target.id}, "
        f"baseline_repeat_rate={rates.baseline_repeat_rate} (n={rates.baseline_count}), "
        f"post_repeat_rate={rates.post_repeat_rate} (n={rates.post_count})"
    )


def seed_data(
    reset: bool = False,
    load_sample: bool = False,
    run_pipeline_flag: bool = False,
    demo_intervention: bool = False,
    meta_path: Path = _GROUND_TRUTH_META_PATH,
) -> IngestReport | None:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.DEMO_USER_PASSWORD:
        raise ValueError(
            "DEMO_USER_PASSWORD environment variable must be set to run the seed script."
        )

    ref_data = json.loads(_REFERENCE_DATA_PATH.read_text(encoding="utf-8"))

    connect_args = {}
    if settings.DATABASE_URL.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(settings.DATABASE_URL, connect_args=connect_args)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    hashed_pw = hash_password(settings.DEMO_USER_PASSWORD)
    db = session_factory()
    report: IngestReport | None = None
    try:
        if reset:
            db.query(Review).delete()
            db.query(Intervention).delete()
            db.query(Alert).delete()
            db.query(Complaint).delete()
            db.query(Cluster).delete()
            db.query(PipelineRun).delete()
            db.query(AuditLog).delete()
            db.query(ServiceStandard).delete()
            db.query(Category).delete()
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
        for dept in ref_data["departments"]:
            dept_name = dept["name"]
            existing_dept = db.query(Department).filter(Department.name == dept_name).first()
            if not existing_dept:
                new_dept = Department(name=dept_name)
                db.add(new_dept)
                db.flush()
                dept_map[dept_name] = new_dept.id
            else:
                dept_map[dept_name] = existing_dept.id

        # 3. Categories and service standards (idempotent)
        for cat in ref_data["categories"]:
            dept_id = dept_map[cat["department"]]
            existing_cat = (
                db.query(Category)
                .filter(Category.department_id == dept_id, Category.name == cat["name"])
                .first()
            )
            if not existing_cat:
                existing_cat = Category(department_id=dept_id, name=cat["name"])
                db.add(existing_cat)
                db.flush()

            existing_std = (
                db.query(ServiceStandard)
                .filter(ServiceStandard.category_id == existing_cat.id)
                .first()
            )
            if not existing_std:
                db.add(
                    ServiceStandard(
                        category_id=existing_cat.id,
                        standard_days=int(cat["standard_days"]),
                    )
                )

        # 4. Demo Users (idempotent)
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

        if load_sample:
            csv_bytes = _SAMPLE_CSV_PATH.read_bytes()
            report = ingest_csv_bytes(db=db, file_bytes=csv_bytes, actor_id=None)
            print(
                f"Sample ingest complete: accepted={report.accepted}, "
                f"rejected={report.rejected}, duplicates={report.duplicates}"
            )

        if run_pipeline_flag:
            admin_user = db.query(User).filter(User.email == "admin@nivara.gov.in").first()
            if admin_user is None:
                raise RuntimeError("Admin user not found; cannot record pipeline_runs.triggered_by")
            t0 = time.perf_counter()
            try:
                summary = run_pipeline(
                    db=db,
                    triggered_by=admin_user.id,
                    actor_id=None,
                    department_id=None,
                )
            except AppError as exc:
                if exc.status_code == 409:
                    print(
                        f"Pipeline refused (409 {exc.code}): {exc.message} "
                        "Re-run with --reset to rebuild."
                    )
                    return report
                raise
            elapsed = time.perf_counter() - t0
            print(
                f"Pipeline complete: complaints_processed={summary.run.complaints_processed}, "
                f"clusters_written={summary.run.clusters_written}, "
                f"embedding_method={summary.run.embedding_method}, "
                f"llm_clusters={summary.llm_clusters}, "
                f"rules_clusters={summary.rules_clusters}, "
                f"blocks={summary.block_count}, "
                f"largest_block={summary.largest_block_size}, "
                f"cache_hits={summary.cache_hits}, "
                f"cache_misses={summary.cache_misses}, "
                f"elapsed_s={elapsed:.2f}"
            )

        if demo_intervention:
            _create_demo_intervention(
                db, meta_path=meta_path, window_weeks=settings.INTERVENTION_WINDOW_WEEKS
            )
    finally:
        db.close()

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed Nivara reference data")
    parser.add_argument("--reset", action="store_true", help="Reset existing reference data")
    parser.add_argument(
        "--load-sample",
        action="store_true",
        help="Load synthetic sample CSV through the ingest service",
    )
    parser.add_argument(
        "--run-pipeline",
        action="store_true",
        help="Run embed, cluster, signals, alerts, and root-cause pipeline",
    )
    parser.add_argument(
        "--demo-intervention",
        action="store_true",
        help="Create the synthetic E1 demo intervention on P1",
    )
    args = parser.parse_args()
    seed_data(
        reset=args.reset,
        load_sample=args.load_sample,
        run_pipeline_flag=args.run_pipeline,
        demo_intervention=args.demo_intervention,
    )
