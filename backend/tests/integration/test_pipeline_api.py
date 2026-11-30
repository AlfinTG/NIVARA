import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog, PipelineRun
from app.models.orm.reference import Category, Department, ServiceStandard
from app.models.orm.users import User
from app.services.ingest import ingest_csv_bytes

_REPO_ROOT = Path(__file__).resolve().parents[3]
_TINY_SAMPLE_CSV = _REPO_ROOT / "data" / "output" / "tiny_upload_sample.csv"
_REFERENCE_DATA = _REPO_ROOT / "data" / "output" / "reference_data.json"


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_ref_and_sample(db: Session) -> dict[str, Department]:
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
    ingest_csv_bytes(db=db, file_bytes=_TINY_SAMPLE_CSV.read_bytes(), actor_id=None)
    return dept_map


def test_pipeline_run_auth_and_roles(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    # No token -> 401
    assert client.post("/api/v1/pipeline/run").status_code == 401
    assert client.get("/api/v1/pipeline/runs").status_code == 401

    # Officer -> 403
    officer_tok = _login(client, "officer@test.gov.in")
    assert (
        client.post(
            "/api/v1/pipeline/run", headers={"Authorization": f"Bearer {officer_tok}"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/pipeline/runs", headers={"Authorization": f"Bearer {officer_tok}"}
        ).status_code
        == 403
    )

    # Admin -> 403 on POST /run, 200 on GET /runs
    admin_tok = _login(client, "admin@test.gov.in")
    assert (
        client.post(
            "/api/v1/pipeline/run", headers={"Authorization": f"Bearer {admin_tok}"}
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/pipeline/runs", headers={"Authorization": f"Bearer {admin_tok}"}
        ).status_code
        == 200
    )


def test_pipeline_run_scoping_persistence_and_rerun_idempotency(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    dept_map = _seed_ref_and_sample(temp_db)
    water_dept = dept_map["Water Supply"]
    sup_tok = _login(client, "supervisor@test.gov.in")

    # First run (Water Supply supervisor only)
    resp1 = client.post(
        "/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"}
    )
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert body1["run"]["status"] == "completed"
    assert body1["run"]["embedding_method"] == "tfidf"

    clusters = temp_db.query(Cluster).all()
    assert all(c.department_id == water_dept.id for c in clusters)
    for cl in clusters:
        assert cl.size >= 3
        assigned_count = temp_db.query(Complaint).filter(Complaint.cluster_id == cl.id).count()
        assert assigned_count == cl.size

    # Complaints in other departments remain untouched (cluster_id is None)
    other_assigned = (
        temp_db.query(Complaint)
        .filter(Complaint.department_id != water_dept.id, Complaint.cluster_id.is_not(None))
        .count()
    )
    assert other_assigned == 0

    # Re-run replaces clusters without duplicating them
    resp2 = client.post(
        "/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"}
    )
    assert resp2.status_code == 200
    assert temp_db.query(Cluster).count() == len(clusters)

    # Run record and audit row written with no complaint text
    runs_resp = client.get(
        "/api/v1/pipeline/runs", headers={"Authorization": f"Bearer {sup_tok}"}
    )
    assert runs_resp.status_code == 200
    assert runs_resp.json()["total"] == 2

    audits = temp_db.query(AuditLog).filter(AuditLog.action == "pipeline.run.completed").all()
    assert len(audits) == 2
    for a in audits:
        assert "text_redacted" not in json.dumps(a.output_snapshot)


def test_pipeline_forced_failure_marks_run_failed(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_ref_and_sample(temp_db)
    sup_tok = _login(client, "supervisor@test.gov.in")

    def boom(*_args, **_kwargs):
        raise RuntimeError("forced failure")

    monkeypatch.setattr("app.services.pipeline.cluster_complaints", boom)

    resp = client.post(
        "/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"}
    )
    assert resp.status_code == 500
    err = resp.json()
    assert err["code"] == "PIPELINE_FAILED"
    assert "traceback" not in json.dumps(err).lower()

    run = temp_db.query(PipelineRun).one()
    assert run.status == "failed"
    assert run.error_code == "RuntimeError"
