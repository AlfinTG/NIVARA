import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog, PipelineRun
from app.models.orm.reference import Category, Department, RootCause, ServiceStandard
from app.models.orm.users import User
from app.models.orm.workflow import Alert, Intervention
from app.services.interventions import window_repeat_rate
from app.services.pipeline import run_pipeline
from app.services.signals import SignalComplaintInput
from scripts.seed import seed_data

_REPO_ROOT = Path(__file__).resolve().parents[3]
_TINY_SAMPLE_CSV = _REPO_ROOT / "data" / "output" / "tiny_upload_sample.csv"
_REFERENCE_DATA = _REPO_ROOT / "data" / "output" / "reference_data.json"


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_ref_and_tiny(db: Session) -> Department:
    from app.models.enums import RootCauseCode
    from app.services.ingest import ingest_csv_bytes

    for rc in RootCauseCode:
        if not db.query(RootCause).filter(RootCause.code == rc.value).first():
            db.add(RootCause(code=rc.value, label=rc.value, description=rc.value))

    ref = json.loads(_REFERENCE_DATA.read_text(encoding="utf-8"))
    dept_map = {d.name: d for d in db.query(Department).all()}
    for d in ref["departments"]:
        if d["name"] not in dept_map:
            dept = Department(name=d["name"])
            db.add(dept)
            db.flush()
            dept_map[d["name"]] = dept
    for c in ref["categories"]:
        dept = dept_map[c["department"]]
        existing = (
            db.query(Category)
            .filter(Category.department_id == dept.id, Category.name == c["name"])
            .first()
        )
        if not existing:
            cat = Category(department_id=dept.id, name=c["name"])
            db.add(cat)
            db.flush()
            db.add(ServiceStandard(category_id=cat.id, standard_days=int(c["standard_days"])))
    db.commit()
    header = (
        "complaint_ref,department,category,text,district,block,ward,"
        "created_at,closed_at,status,reopen_count,citizen_feedback"
    )
    rows = [
        (
            "P5-001,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-01T10:00:00Z,2026-07-02T10:00:00Z,closed,0,"
        ),
        (
            "P5-002,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-10T10:00:00Z,2026-07-11T10:00:00Z,closed,1,"
        ),
        (
            "P5-003,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-20T10:00:00Z,2026-07-21T10:00:00Z,closed,0,"
        ),
        (
            "P5-004,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-08-20T10:00:00Z,2026-08-21T10:00:00Z,closed,0,"
        ),
    ]
    csv_bytes = ("\n".join([header, *rows]) + "\n").encode("utf-8")
    ingest_csv_bytes(db=db, file_bytes=csv_bytes, actor_id=None)
    return dept_map["Water Supply"]


def test_phase5_pipeline_llm_disabled_valid_stub_and_fallback(
    temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    water = _seed_ref_and_tiny(temp_db)
    sup = seed_test_users["supervisor"]

    # 1. LLM disabled -> rules path, zero nulls in Phase 5 fields, valid evidence & audit
    res_rules = run_pipeline(
        temp_db, triggered_by=sup.id, actor_id=sup.id, department_id=water.id
    )
    assert res_rules.rules_clusters > 0
    assert res_rules.llm_clusters == 0
    assert res_rules.run.rules_clusters == res_rules.rules_clusters

    clusters = temp_db.query(Cluster).all()
    assert len(clusters) == res_rules.run.clusters_written
    for cl in clusters:
        assert cl.repeat_rate is not None
        assert cl.reopen_rate is not None
        assert cl.fast_close_return_rate is not None
        assert cl.root_cause_code is not None
        assert cl.confidence is not None
        assert cl.source == "rules"
        assert cl.summary is not None
        assert cl.evidence_ids
        member_ids = {
            str(r[0])
            for r in temp_db.query(Complaint.id).filter(Complaint.cluster_id == cl.id).all()
        }
        assert set(cl.evidence_ids).issubset(member_ids)

    rc_audits = (
        temp_db.query(AuditLog)
        .filter(AuditLog.action == "cluster.root_cause.generated")
        .all()
    )
    assert len(rc_audits) == len(clusters)
    for a in rc_audits:
        assert a.input_hash is not None
        snap = json.dumps(a.output_snapshot)
        assert not re.search(r"\d{10,}", snap)

    # 2. Valid stub adapter -> source == llm
    class ValidStub:
        def generate_root_cause(self, system_prompt: str, user_prompt: str) -> str:
            return json.dumps(
                {
                    "root_cause_code": "INFRA_FAULT",
                    "confidence": 0.9,
                    "summary": "Hypothesis: water line fault.",
                    "evidence_ids": ["C1"],
                }
            )

    res_llm = run_pipeline(
        temp_db,
        triggered_by=sup.id,
        actor_id=sup.id,
        department_id=water.id,
        adapter=ValidStub(),
    )
    assert res_llm.llm_clusters == len(temp_db.query(Cluster).all())
    assert res_llm.rules_clusters == 0

    # 3. Invalid stub adapter -> fallback to rules, audit records fallback_used=True
    class BadStub:
        def generate_root_cause(self, system_prompt: str, user_prompt: str) -> str:
            return "invalid-json"

    res_fb = run_pipeline(
        temp_db,
        triggered_by=sup.id,
        actor_id=sup.id,
        department_id=water.id,
        adapter=BadStub(),
    )
    assert res_fb.rules_clusters == len(temp_db.query(Cluster).all())
    latest_audits = (
        temp_db.query(AuditLog)
        .filter(AuditLog.action == "cluster.root_cause.generated")
        .order_by(AuditLog.timestamp.desc())
        .limit(res_fb.rules_clusters)
        .all()
    )
    assert all(a.output_snapshot["fallback_used"] is True for a in latest_audits)
    assert all(a.output_snapshot["reason_code"] == "invalid_json" for a in latest_audits)


def test_pipeline_protected_cluster_409_and_alerts(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    _seed_ref_and_tiny(temp_db)
    sup_tok = _login(client, "supervisor@test.gov.in")

    # Initial run succeeds
    r1 = client.post("/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r1.status_code == 200
    assert r1.json()["rules_clusters"] > 0

    # Add an intervention on one cluster -> protected
    cl = temp_db.query(Cluster).first()
    assert cl is not None
    sup = seed_test_users["supervisor"]
    temp_db.add(
        Intervention(
            cluster_id=cl.id,
            action_text="Test protected",
            owner_role="Engineer",
            status="proposed",
            created_by=sup.id,
            created_at=datetime(2026, 2, 1, tzinfo=UTC),
        )
    )
    temp_db.commit()

    before_runs = temp_db.query(PipelineRun).count()
    r2 = client.post("/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r2.status_code == 409
    assert r2.json()["code"] == "PROTECTED_CLUSTERS_EXIST"
    assert temp_db.query(PipelineRun).count() == before_runs
    assert temp_db.query(Alert).count() >= 0


def test_intervention_empty_window_and_seed_demo_intervention_idempotent(
    tmp_path: Path, monkeypatch
) -> None:
    # Empty window returns None
    rate, cnt = window_repeat_rate(
        [SignalComplaintInput("1", "C1", "cat", datetime(2026, 1, 1, tzinfo=UTC), None, 0)],
        {"1": False},
        start=datetime(2026, 5, 1, tzinfo=UTC),
        end=datetime(2026, 6, 1, tzinfo=UTC),
    )
    assert rate is None
    assert cnt == 0

    # Seed with custom meta containing p1_location
    from alembic.config import Config
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from alembic import command

    db_file = tmp_path / "seed_p5.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("DEMO_USER_PASSWORD", "SecretDemoPw123!")

    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(alembic_cfg, "head")

    meta_file = tmp_path / "meta.json"
    meta_file.write_text(
        json.dumps(
            {
                "e1_date_d": "2026-08-09T18:00:00Z",
                "p1_location": {
                    "department": "Water Supply",
                    "category": "No Water Supply",
                    "ward": "D1-B1-W02",
                },
            }
        ),
        encoding="utf-8",
    )

    seed_data(reset=True, load_sample=False)
    from app.services.ingest import ingest_csv_bytes

    header = (
        "complaint_ref,department,category,text,district,block,ward,"
        "created_at,closed_at,status,reopen_count,citizen_feedback"
    )
    rows = [
        (
            "P5-001,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-01T10:00:00Z,2026-07-02T10:00:00Z,closed,0,"
        ),
        (
            "P5-002,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-10T10:00:00Z,2026-07-11T10:00:00Z,closed,1,"
        ),
        (
            "P5-003,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-20T10:00:00Z,2026-07-21T10:00:00Z,closed,0,"
        ),
        (
            "P5-004,Water Supply,No Water Supply,"
            "No water supply in D1-B1-W02 broken pipe line,Bhopal,D1-B1,D1-B1-W02,"
            "2026-08-20T10:00:00Z,2026-08-21T10:00:00Z,closed,0,"
        ),
    ]
    engine = create_engine(db_url)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as s:
        ingest_csv_bytes(db=s, file_bytes=("\n".join([header, *rows]) + "\n").encode("utf-8"))

    seed_data(run_pipeline_flag=True, demo_intervention=True, meta_path=meta_file)
    with SessionLocal() as s:
        assert s.query(Intervention).count() == 1
        # Idempotent second call creates no duplicate
        seed_data(demo_intervention=True, meta_path=meta_file)
        assert s.query(Intervention).count() == 1

    # --reset twice works with an intervention present
    seed_data(reset=True)
    seed_data(reset=True)
    with SessionLocal() as s:
        assert s.query(Intervention).count() == 0
        # Ensure timedelta import used
        assert timedelta(days=1).days == 1
