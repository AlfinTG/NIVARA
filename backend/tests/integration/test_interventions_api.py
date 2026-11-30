import json
import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password
from app.models.enums import InterventionStatus, RootCauseCode, UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User
from app.models.orm.workflow import Intervention
from app.services.interventions import transition_intervention_status
from app.services.templates import get_templates_for_cause
from scripts.seed import seed_data


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_fixture(db: Session) -> dict[str, uuid.UUID]:
    for rc in RootCauseCode:
        if not db.query(RootCause).filter(RootCause.code == rc.value).first():
            db.add(RootCause(code=rc.value, label=rc.value, description=rc.value))

    water = db.query(Department).filter(Department.name == "Water Supply").one()
    san = Department(name="Sanitation")
    db.add(san)
    db.flush()

    cat_w = Category(department_id=water.id, name="No Water Supply")
    cat_s = Category(department_id=san.id, name="Drainage Blockage")
    db.add_all([cat_w, cat_s])
    db.flush()

    indore_off = User(
        email="indore@test.gov.in",
        password_hash=hash_password("ValidPassword123!"),
        role=UserRole.OFFICER.value,
        district_scope="Indore",
        department_scope=None,
        is_active=True,
    )
    db.add(indore_off)
    db.flush()

    now = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)
    c1_id = uuid.uuid4()
    c2_id = uuid.uuid4()
    cl1 = Cluster(
        id=c1_id,
        department_id=water.id,
        category_id=cat_w.id,
        district=None,
        block=None,
        ward="D1-B1-W01",
        location_level="ward",
        location_share=1.0,
        size=3,
        repeat_rate=0.66,
        reopen_rate=0.0,
        fast_close_return_rate=0.0,
        root_cause_code=RootCauseCode.INFRA_FAULT.value,
        confidence=0.7,
        source="rules",
        summary="Hypothesis: broken line",
        evidence_ids=[],
        first_seen=now - timedelta(days=10),
        last_seen=now,
        status="new",
    )
    cl2 = Cluster(
        id=c2_id,
        department_id=san.id,
        category_id=cat_s.id,
        district="Indore",
        block=None,
        ward=None,
        location_level="district",
        location_share=1.0,
        size=3,
        repeat_rate=0.0,
        reopen_rate=0.0,
        fast_close_return_rate=0.0,
        root_cause_code=RootCauseCode.STAFF_SHORTAGE.value,
        confidence=0.7,
        source="rules",
        summary="Hypothesis: staff shortage",
        evidence_ids=[],
        first_seen=now - timedelta(days=10),
        last_seen=now,
        status="new",
    )
    db.add_all([cl1, cl2])
    db.flush()

    # 3 complaints in Bhopal for cl1 (2 repeats -> baseline_repeat_rate = 2/3)
    for idx, is_rep in enumerate([False, True, True]):
        db.add(
            Complaint(
                id=uuid.uuid4(),
                ref_hash=f"p7-c1-{idx}",
                department_id=water.id,
                category_id=cat_w.id,
                text_redacted="No water",
                language="en",
                district="Bhopal",
                block="D1-B1",
                ward="D1-B1-W01",
                created_at=now - timedelta(days=2 - idx),
                closed_at=None,
                status="open",
                reopen_count=0,
                cluster_id=c1_id,
                is_repeat=is_rep,
            )
        )
    # 3 complaints in Indore for cl2
    for idx in range(3):
        db.add(
            Complaint(
                id=uuid.uuid4(),
                ref_hash=f"p7-c2-{idx}",
                department_id=san.id,
                category_id=cat_s.id,
                text_redacted="Blocked drain",
                language="en",
                district="Indore",
                block=None,
                ward=None,
                created_at=now - timedelta(days=idx),
                closed_at=None,
                status="open",
                reopen_count=0,
                cluster_id=c2_id,
                is_repeat=False,
            )
        )
    db.commit()
    return {"c1": c1_id, "c2": c2_id}


def test_templates_cover_all_9_causes() -> None:
    for code in RootCauseCode:
        tmpls = get_templates_for_cause(code)
        assert 2 <= len(tmpls) <= 3
        for t in tmpls:
            assert t.template_id
            assert t.action_text
            assert t.owner_role
            assert t.suggested_due_days > 0


def test_suggested_actions_auth_scope_and_review_effects(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    ids = _seed_fixture(temp_db)
    off_tok = _login(client, "officer@test.gov.in")
    adm_tok = _login(client, "admin@test.gov.in")
    ind_tok = _login(client, "indore@test.gov.in")

    # 401, 403 admin, 404 out-of-scope
    assert client.get(f"/api/v1/clusters/{ids['c1']}/suggested-actions").status_code == 401
    assert (
        client.get(
            f"/api/v1/clusters/{ids['c1']}/suggested-actions",
            headers={"Authorization": f"Bearer {adm_tok}"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/v1/clusters/{ids['c1']}/suggested-actions",
            headers={"Authorization": f"Bearer {ind_tok}"},
        ).status_code
        == 404
    )

    # AI hypothesis -> INFRA_FAULT
    r1 = client.get(
        f"/api/v1/clusters/{ids['c1']}/suggested-actions",
        headers={"Authorization": f"Bearer {off_tok}"},
    )
    assert r1.status_code == 200
    assert r1.json()["effective_root_cause_code"] == "INFRA_FAULT"
    assert r1.json()["cause_origin"] == "ai_hypothesis"

    # Edited review -> PROCESS_DELAY
    client.post(
        f"/api/v1/clusters/{ids['c1']}/reviews",
        headers={"Authorization": f"Bearer {off_tok}"},
        json={"decision": "edited", "edited_code": "PROCESS_DELAY"},
    )
    r2 = client.get(
        f"/api/v1/clusters/{ids['c1']}/suggested-actions",
        headers={"Authorization": f"Bearer {off_tok}"},
    )
    assert r2.json()["effective_root_cause_code"] == "PROCESS_DELAY"
    assert r2.json()["cause_origin"] == "officer_edit"

    # Rejected review -> OTHER_UNCLEAR fallback
    client.post(
        f"/api/v1/clusters/{ids['c1']}/reviews",
        headers={"Authorization": f"Bearer {off_tok}"},
        json={"decision": "rejected"},
    )
    r3 = client.get(
        f"/api/v1/clusters/{ids['c1']}/suggested-actions",
        headers={"Authorization": f"Bearer {off_tok}"},
    )
    assert r3.json()["effective_root_cause_code"] == "OTHER_UNCLEAR"
    assert r3.json()["cause_origin"] == "rejected_fallback"


def test_interventions_crud_scoping_redaction_and_transition_matrix(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User], caplog
) -> None:
    ids = _seed_fixture(temp_db)
    caplog.set_level(logging.DEBUG)

    off_tok = _login(client, "officer@test.gov.in")
    sup_tok = _login(client, "supervisor@test.gov.in")
    adm_tok = _login(client, "admin@test.gov.in")
    ind_tok = _login(client, "indore@test.gov.in")

    # 401 on all routes
    assert client.post("/api/v1/interventions", json={}).status_code == 401
    assert client.get("/api/v1/interventions").status_code == 401
    r_patch_unauth = client.patch(
        f"/api/v1/interventions/{uuid.uuid4()}/status", json={"status": "accepted"}
    )
    assert r_patch_unauth.status_code == 401

    # Past due_date -> 400
    past_due = (date.today() - timedelta(days=1)).isoformat()
    assert (
        client.post(
            "/api/v1/interventions",
            headers={"Authorization": f"Bearer {off_tok}"},
            json={
                "cluster_id": str(ids["c1"]),
                "action_text": "Fix line",
                "owner_role": "Engineer",
                "due_date": past_due,
            },
        ).status_code
        == 400
    )

    # Out-of-scope create -> 404
    assert (
        client.post(
            "/api/v1/interventions",
            headers={"Authorization": f"Bearer {ind_tok}"},
            json={
                "cluster_id": str(ids["c1"]),
                "action_text": "Fix line",
                "owner_role": "Engineer",
            },
        ).status_code
        == 404
    )

    # Create as officer with phone in action_text -> redacted, baseline=2/3, n=3
    secret_action = "Call 9990012345 and inspect line"
    r_create = client.post(
        "/api/v1/interventions",
        headers={"Authorization": f"Bearer {off_tok}"},
        json={
            "cluster_id": str(ids["c1"]),
            "action_text": secret_action,
            "owner_role": "Field Engineer",
            "template_id": "INFRA_1",
        },
    )
    assert r_create.status_code == 200
    created = r_create.json()
    inv_id = created["id"]
    assert created["status"] == "proposed"
    assert "[PHONE]" in created["action_text"]
    assert "9990012345" not in created["action_text"]
    assert created["baseline_window_count"] == 3
    assert abs(created["baseline_repeat_rate"] - (2 / 3)) < 1e-6
    assert created["measurement_note"] == "baseline_only_pending_data"
    assert secret_action not in caplog.text

    # Scoping: admin sees it, indore officer does not
    adm_list = client.get("/api/v1/interventions", headers={"Authorization": f"Bearer {adm_tok}"})
    assert adm_list.json()["total"] == 1
    ind_list = client.get("/api/v1/interventions", headers={"Authorization": f"Bearer {ind_tok}"})
    assert ind_list.json()["total"] == 0

    # Officer cannot accept (403); invalid transition proposed->done (400)
    assert (
        client.patch(
            f"/api/v1/interventions/{inv_id}/status",
            headers={"Authorization": f"Bearer {off_tok}"},
            json={"status": "accepted"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/interventions/{inv_id}/status",
            headers={"Authorization": f"Bearer {sup_tok}"},
            json={"status": "done"},
        ).status_code
        == 400
    )

    # Supervisor accepts -> cluster moves to actioned
    r_acc = client.patch(
        f"/api/v1/interventions/{inv_id}/status",
        headers={"Authorization": f"Bearer {sup_tok}"},
        json={"status": "accepted"},
    )
    assert r_acc.status_code == 200
    assert r_acc.json()["status"] == "accepted"
    assert temp_db.query(Cluster).filter(Cluster.id == ids["c1"]).one().status == "actioned"

    # Officer cannot drop accepted (403)
    assert (
        client.patch(
            f"/api/v1/interventions/{inv_id}/status",
            headers={"Authorization": f"Bearer {off_tok}"},
            json={"status": "dropped"},
        ).status_code
        == 403
    )

    # Officer starts -> in_progress -> done (post stays null since data ends in Feb 2026)
    assert (
        client.patch(
            f"/api/v1/interventions/{inv_id}/status",
            headers={"Authorization": f"Bearer {off_tok}"},
            json={"status": "in_progress"},
        ).status_code
        == 200
    )
    r_done = client.patch(
        f"/api/v1/interventions/{inv_id}/status",
        headers={"Authorization": f"Bearer {off_tok}"},
        json={"status": "done"},
    )
    assert r_done.status_code == 200
    assert r_done.json()["post_repeat_rate"] is None
    assert r_done.json()["measurement_note"] == "baseline_only_pending_data"

    # Terminal state cannot move (400)
    assert (
        client.patch(
            f"/api/v1/interventions/{inv_id}/status",
            headers={"Authorization": f"Bearer {sup_tok}"},
            json={"status": "dropped"},
        ).status_code
        == 400
    )

    # Audit rows contain no action_text
    audits = temp_db.query(AuditLog).filter(AuditLog.entity == "interventions").all()
    assert len(audits) == 4
    assert all("action_text" not in json.dumps(a.output_snapshot) for a in audits)

    # Pipeline run after intervention returns 409
    r_pipe = client.post("/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r_pipe.status_code == 409


def test_transition_race_condition_returns_409(
    temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    ids = _seed_fixture(temp_db)
    sup = seed_test_users["supervisor"]
    inv = Intervention(
        cluster_id=ids["c1"],
        action_text="Test race",
        owner_role="Engineer",
        status=InterventionStatus.ACCEPTED.value,
        created_by=sup.id,
        created_at=datetime.now(UTC),
    )
    temp_db.add(inv)
    temp_db.commit()

    # Caller passes stale expected_from_status='proposed' when DB already has 'accepted'
    with pytest.raises(AppError) as exc:
        transition_intervention_status(
            temp_db,
            intervention_id=inv.id,
            user=sup,
            new_status=InterventionStatus.ACCEPTED,
            expected_from_status=InterventionStatus.PROPOSED.value,
        )
    assert exc.value.status_code == 409
    assert exc.value.code == "STATUS_CHANGED"


def test_seed_demo_intervention_backfills_counts_and_resets(tmp_path: Path, monkeypatch) -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from alembic import command
    from app.services.ingest import ingest_csv_bytes

    db_file = tmp_path / "seed_p7.db"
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

    seed_data(reset=True)
    header = (
        "complaint_ref,department,category,text,district,block,ward,"
        "created_at,closed_at,status,reopen_count,citizen_feedback"
    )
    rows = [
        (
            "R1,Water Supply,No Water Supply,No water broken pipe,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-01T10:00:00Z,2026-07-02T10:00:00Z,closed,0,"
        ),
        (
            "R2,Water Supply,No Water Supply,No water broken pipe,Bhopal,D1-B1,D1-B1-W02,"
            "2026-07-10T10:00:00Z,2026-07-11T10:00:00Z,closed,0,"
        ),
        (
            "R3,Water Supply,No Water Supply,No water broken pipe,Bhopal,D1-B1,D1-B1-W02,"
            "2026-08-20T10:00:00Z,2026-08-21T10:00:00Z,closed,0,"
        ),
    ]
    engine = create_engine(db_url)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as s:
        ingest_csv_bytes(db=s, file_bytes=("\n".join([header, *rows]) + "\n").encode("utf-8"))

    seed_data(run_pipeline_flag=True, demo_intervention=True, meta_path=meta_file)
    with SessionLocal() as s:
        inv = s.query(Intervention).one()
        assert inv.baseline_window_count == 2
        assert inv.post_window_count == 1
        assert s.query(Cluster).one().status == "actioned"

        # Simulate Phase 5 row with null counts -> backfill works
        inv.baseline_window_count = None
        inv.post_window_count = None
        s.commit()

    seed_data(demo_intervention=True, meta_path=meta_file)
    with SessionLocal() as s:
        inv2 = s.query(Intervention).one()
        assert inv2.baseline_window_count == 2
        assert inv2.post_window_count == 1

    # --reset twice works cleanly
    seed_data(reset=True)
    seed_data(reset=True)
    with SessionLocal() as s:
        assert s.query(Intervention).count() == 0
