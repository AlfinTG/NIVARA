import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog
from app.models.orm.reference import Category, Department, ServiceStandard
from app.models.orm.users import User
from app.services.ingest import REQUIRED_COLUMNS

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REFERENCE_DATA = _REPO_ROOT / "data" / "output" / "reference_data.json"
_TINY_SAMPLE_CSV = _REPO_ROOT / "data" / "output" / "tiny_upload_sample.csv"


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_all_departments_and_categories(db: Session) -> None:
    ref = json.loads(_REFERENCE_DATA.read_text(encoding="utf-8"))
    dept_map = {d.name: d.id for d in db.query(Department).all()}
    for d in ref["departments"]:
        if d["name"] not in dept_map:
            dept = Department(name=d["name"])
            db.add(dept)
            db.flush()
            dept_map[d["name"]] = dept.id
    for c in ref["categories"]:
        dept_id = dept_map[c["department"]]
        existing = (
            db.query(Category)
            .filter(Category.department_id == dept_id, Category.name == c["name"])
            .first()
        )
        if not existing:
            cat = Category(department_id=dept_id, name=c["name"])
            db.add(cat)
            db.flush()
            db.add(ServiceStandard(category_id=cat.id, standard_days=int(c["standard_days"])))
    db.commit()


def test_ingest_upload_auth_and_roles(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    csv_bytes = (",".join(REQUIRED_COLUMNS) + "\n").encode("utf-8")

    # No token -> 401
    resp = client.post(
        "/api/v1/ingest/upload",
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 401

    # Officer -> 403
    officer_tok = _login(client, "officer@test.gov.in")
    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {officer_tok}"},
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 403

    # Admin -> 403
    admin_tok = _login(client, "admin@test.gov.in")
    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {admin_tok}"},
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 403


def test_ingest_upload_supervisor_scope_and_audit(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    _seed_all_departments_and_categories(temp_db)
    sup_tok = _login(client, "supervisor@test.gov.in")  # Water Supply supervisor

    # Tiny sample has all 3 departments: Water Supply accepted, others rejected as out-of-scope
    sample_bytes = _TINY_SAMPLE_CSV.read_bytes()
    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {sup_tok}"},
        files={"file": ("tiny_upload_sample.csv", sample_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["accepted"] > 0
    assert body["rejected"] > 0
    assert any(e["reason_code"] == "DEPARTMENT_OUT_OF_SCOPE" for e in body["row_errors"])

    # Audit log written with actor_id and no complaint text
    audit = temp_db.query(AuditLog).filter(AuditLog.action == "ingest.upload").one()
    assert audit.actor_id == seed_test_users["supervisor"].id
    assert audit.input_hash is not None
    assert "text" not in json.dumps(audit.output_snapshot)
    assert temp_db.query(Complaint).count() == body["accepted"]


def test_ingest_upload_bad_extension_and_bad_csv(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    sup_tok = _login(client, "supervisor@test.gov.in")

    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {sup_tok}"},
        files={"file": ("not_csv.txt", b"hello", "text/plain")},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "INVALID_FILE_TYPE"

    resp_bad = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {sup_tok}"},
        files={"file": ("bad.csv", b"col1,col2\n1,2\n", "text/csv")},
    )
    assert resp_bad.status_code == 400
    assert resp_bad.json()["code"] == "MISSING_COLUMNS"


def test_ingest_upload_rejects_oversized_file(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    from app.core.config import get_settings

    sup_tok = _login(client, "supervisor@test.gov.in")
    max_bytes = get_settings().MAX_UPLOAD_MB * 1024 * 1024
    payload = b"x" * (max_bytes + 1)
    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {sup_tok}"},
        files={"file": ("oversized.csv", payload, "text/csv")},
    )
    assert resp.status_code == 413
    assert resp.json()["code"] == "PAYLOAD_TOO_LARGE"


def test_ingest_upload_rejects_invalid_utf8(
    client: TestClient, seed_test_users: dict[str, User]
) -> None:
    sup_tok = _login(client, "supervisor@test.gov.in")
    resp = client.post(
        "/api/v1/ingest/upload",
        headers={"Authorization": f"Bearer {sup_tok}"},
        files={"file": ("invalid_encoding.csv", bytes([0xff, 0xfe, 0xfa]), "text/csv")},
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "INVALID_ENCODING"


def test_ingest_upload_deduplicates_repeated_file(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    _seed_all_departments_and_categories(temp_db)
    sup_tok = _login(client, "supervisor@test.gov.in")
    headers = {"Authorization": f"Bearer {sup_tok}"}
    sample_bytes = _TINY_SAMPLE_CSV.read_bytes()

    first = client.post(
        "/api/v1/ingest/upload", headers=headers,
        files={"file": ("sample.csv", sample_bytes, "text/csv")},
    )
    assert first.status_code == 200
    assert first.json()["accepted"] > 0

    second = client.post(
        "/api/v1/ingest/upload", headers=headers,
        files={"file": ("sample.csv", sample_bytes, "text/csv")},
    )
    assert second.status_code == 200
    assert second.json()["accepted"] == 0
    assert second.json()["duplicates"] > 0
