import json
import logging
import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import RootCauseCode, UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog
from app.models.orm.reference import Category, Department, RootCause
from app.models.orm.users import User


def _login(client: TestClient, email: str, password: str = "ValidPassword123!") -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return str(resp.json()["access_token"])


def _seed_clusters_fixture(db: Session, seed_users: dict[str, User]) -> dict[str, uuid.UUID]:
    for rc in RootCauseCode:
        if not db.query(RootCause).filter(RootCause.code == rc.value).first():
            db.add(
                RootCause(
                    code=rc.value,
                    label=f"{rc.value.title()} / हिन्दी",
                    description=f"Desc for {rc.value}",
                )
            )

    water = db.query(Department).filter(Department.name == "Water Supply").one()
    sanitation = Department(name="Sanitation and Solid Waste")
    db.add(sanitation)
    db.flush()

    cat_water = Category(department_id=water.id, name="No Water Supply")
    cat_san = Category(department_id=sanitation.id, name="Drainage Blockage")
    db.add_all([cat_water, cat_san])
    db.flush()

    # Second officer in Indore to test cross-district isolation & multi-district cluster
    indore_officer = User(
        email="indore.officer@test.gov.in",
        password_hash=hash_password("ValidPassword123!"),
        role=UserRole.OFFICER.value,
        district_scope="Indore",
        department_scope=None,
        is_active=True,
    )
    db.add(indore_officer)
    db.flush()

    now = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)

    # C1: Ward-level cluster in Bhopal (district=None on Cluster!), Water Supply
    c1_id = uuid.uuid4()
    c1_eids = [uuid.uuid4() for _ in range(3)]
    cl1 = Cluster(
        id=c1_id,
        department_id=water.id,
        category_id=cat_water.id,
        district=None,
        block=None,
        ward="D1-B1-W01",
        location_level="ward",
        location_share=1.0,
        size=3,
        repeat_rate=0.6,
        reopen_rate=0.2,
        fast_close_return_rate=0.1,
        root_cause_code=RootCauseCode.INFRA_FAULT.value,
        confidence=0.4,  # low confidence (< 0.5)
        source="rules",
        summary="Possible cause (hypothesis): pipe issue.",
        evidence_ids=[str(e) for e in c1_eids],
        first_seen=now - timedelta(days=10),
        last_seen=now,
        status="new",
    )

    # C2: Multi-district cluster (Bhopal + Indore) in Sanitation, already actioned
    c2_id = uuid.uuid4()
    c2_eids = [uuid.uuid4() for _ in range(4)]
    cl2 = Cluster(
        id=c2_id,
        department_id=sanitation.id,
        category_id=cat_san.id,
        district="Bhopal",
        block=None,
        ward=None,
        location_level="district",
        location_share=0.5,
        size=4,
        repeat_rate=0.25,
        reopen_rate=0.0,
        fast_close_return_rate=0.0,
        root_cause_code=RootCauseCode.STAFF_SHORTAGE.value,
        confidence=0.8,
        source="llm",
        summary="Hypothesis: staff shortage.",
        evidence_ids=[str(e) for e in c2_eids],
        first_seen=now - timedelta(days=5),
        last_seen=now - timedelta(days=1),
        status="actioned",
    )
    db.add_all([cl1, cl2])
    db.flush()

    complaints = [
        Complaint(
            id=eid,
            ref_hash=f"h1-{idx}",
            department_id=water.id,
            category_id=cat_water.id,
            text_redacted=f"Bhopal water complaint {idx}",
            language="en",
            district="Bhopal",
            block="D1-B1",
            ward="D1-B1-W01",
            created_at=now - timedelta(days=idx),
            closed_at=None,
            status="open",
            reopen_count=0,
            cluster_id=c1_id,
            is_repeat=idx > 0,
        )
        for idx, eid in enumerate(c1_eids)
    ]
    for idx, eid in enumerate(c2_eids):
        dist = "Bhopal" if idx < 2 else "Indore"
        complaints.append(
            Complaint(
                id=eid,
                ref_hash=f"h2-{idx}",
                department_id=sanitation.id,
                category_id=cat_san.id,
                text_redacted=f"{dist} sanitation complaint {idx}",
                language="hi" if idx % 2 else "mixed",
                district=dist,
                block=None,
                ward=None,
                created_at=now - timedelta(days=idx),
                closed_at=None,
                status="open",
                reopen_count=0,
                cluster_id=c2_id,
                is_repeat=idx == 1,
            )
        )
    db.add_all(complaints)
    db.commit()
    return {"c1": c1_id, "c2": c2_id, "water": water.id, "sanitation": sanitation.id}


def test_clusters_list_auth_scoping_filters_and_sorting(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    ids = _seed_clusters_fixture(temp_db, seed_test_users)

    # 401 without token
    assert client.get("/api/v1/clusters").status_code == 401

    admin_tok = _login(client, "admin@test.gov.in")
    bhopal_tok = _login(client, "officer@test.gov.in")
    indore_tok = _login(client, "indore.officer@test.gov.in")
    sup_tok = _login(client, "supervisor@test.gov.in")

    # Admin sees both, default sorted by impact_desc (c1: 3*0.6=1.8 > c2: 4*0.25=1.0)
    r_admin = client.get("/api/v1/clusters", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r_admin.status_code == 200
    items = r_admin.json()["items"]
    assert [it["id"] for it in items] == [str(ids["c1"]), str(ids["c2"])]
    assert items[0]["low_confidence"] is True
    assert items[1]["low_confidence"] is False

    # Ward cluster c1 (district=None on Cluster) is visible to Bhopal officer, 404 to Indore officer
    r_bhopal = client.get("/api/v1/clusters", headers={"Authorization": f"Bearer {bhopal_tok}"})
    assert {it["id"] for it in r_bhopal.json()["items"]} == {str(ids["c1"]), str(ids["c2"])}

    r_indore = client.get("/api/v1/clusters", headers={"Authorization": f"Bearer {indore_tok}"})
    assert [it["id"] for it in r_indore.json()["items"]] == [str(ids["c2"])]

    # District filter uses EXISTS on Complaint.district and matches officer scoping
    r_dist = client.get(
        "/api/v1/clusters?district=Indore",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert [it["id"] for it in r_dist.json()["items"]] == [str(ids["c2"])]

    # Supervisor sees only Water Supply (c1)
    r_sup = client.get("/api/v1/clusters", headers={"Authorization": f"Bearer {sup_tok}"})
    assert [it["id"] for it in r_sup.json()["items"]] == [str(ids["c1"])]

    # Filters & sorting & validation
    assert (
        client.get(
            "/api/v1/clusters?sort=bad_sort", headers={"Authorization": f"Bearer {admin_tok}"}
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/v1/clusters?limit=101", headers={"Authorization": f"Bearer {admin_tok}"}
        ).status_code
        == 400
    )
    r_size = client.get(
        "/api/v1/clusters?sort=size_desc&status=actioned",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert [it["id"] for it in r_size.json()["items"]] == [str(ids["c2"])]


def test_cluster_detail_and_evidence_scoping_and_404(
    client: TestClient, temp_db: Session, seed_test_users: dict[str, User]
) -> None:
    ids = _seed_clusters_fixture(temp_db, seed_test_users)
    bhopal_tok = _login(client, "officer@test.gov.in")
    indore_tok = _login(client, "indore.officer@test.gov.in")
    sup_tok = _login(client, "supervisor@test.gov.in")

    # Out-of-scope returns 404 (Indore officer on c1, Water supervisor on c2)
    assert (
        client.get(
            f"/api/v1/clusters/{ids['c1']}", headers={"Authorization": f"Bearer {indore_tok}"}
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/clusters/{ids['c2']}", headers={"Authorization": f"Bearer {sup_tok}"}
        ).status_code
        == 404
    )

    # Multi-district cluster c2: both officers see evidence_visible=2 < evidence_total=4
    for tok, dist in [(bhopal_tok, "Bhopal"), (indore_tok, "Indore")]:
        det = client.get(
            f"/api/v1/clusters/{ids['c2']}", headers={"Authorization": f"Bearer {tok}"}
        )
        assert det.status_code == 200
        body = det.json()
        assert body["evidence_total"] == 4
        assert body["evidence_visible"] == 2
        assert len(body["timeline"]) == 2
        assert "Bhopal sanitation" not in json.dumps(body)
        assert "Indore sanitation" not in json.dumps(body)

        ev = client.get(
            f"/api/v1/clusters/{ids['c2']}/evidence",
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert ev.status_code == 200
        ev_items = ev.json()["items"]
        assert len(ev_items) == 2
        assert all(dist in item["text_redacted"] for item in ev_items)


def test_cluster_reviews_validation_redaction_audit_and_409_pipeline(
    client: TestClient,
    temp_db: Session,
    seed_test_users: dict[str, User],
    caplog,
) -> None:
    ids = _seed_clusters_fixture(temp_db, seed_test_users)
    caplog.set_level(logging.DEBUG)

    admin_tok = _login(client, "admin@test.gov.in")
    bhopal_tok = _login(client, "officer@test.gov.in")
    indore_tok = _login(client, "indore.officer@test.gov.in")
    sup_tok = _login(client, "supervisor@test.gov.in")

    # 401 no token, 403 admin, 404 out-of-scope
    r_unauth = client.post(
        f"/api/v1/clusters/{ids['c1']}/reviews", json={"decision": "accepted"}
    )
    assert r_unauth.status_code == 401
    assert (
        client.post(
            f"/api/v1/clusters/{ids['c1']}/reviews",
            headers={"Authorization": f"Bearer {admin_tok}"},
            json={"decision": "accepted"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/clusters/{ids['c1']}/reviews",
            headers={"Authorization": f"Bearer {indore_tok}"},
            json={"decision": "accepted"},
        ).status_code
        == 404
    )

    # Validation errors
    assert (
        client.post(
            f"/api/v1/clusters/{ids['c1']}/reviews",
            headers={"Authorization": f"Bearer {bhopal_tok}"},
            json={"decision": "edited"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/clusters/{ids['c1']}/reviews",
            headers={"Authorization": f"Bearer {bhopal_tok}"},
            json={"decision": "accepted", "edited_code": "INFRA_FAULT"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/v1/clusters/{ids['c1']}/reviews",
            headers={"Authorization": f"Bearer {bhopal_tok}"},
            json={"decision": "edited", "edited_code": "INVALID_CODE"},
        ).status_code
        == 400
    )

    # Edited review with phone in note -> redacted, status new->reviewed, AI fields intact
    secret_note = "Check with 9990012345 on site"
    r_edit = client.post(
        f"/api/v1/clusters/{ids['c1']}/reviews",
        headers={"Authorization": f"Bearer {bhopal_tok}"},
        json={
            "decision": "edited",
            "edited_code": "PROCESS_DELAY",
            "note": secret_note,
        },
    )
    assert r_edit.status_code == 200
    assert r_edit.json()["reviewer_role"] == "officer"
    assert "[PHONE]" in r_edit.json()["note"]
    assert "9990012345" not in r_edit.json()["note"]
    assert secret_note not in caplog.text

    cl1 = temp_db.query(Cluster).filter(Cluster.id == ids["c1"]).one()
    assert cl1.status == "reviewed"
    assert cl1.root_cause_code == "INFRA_FAULT"  # AI hypothesis never overwritten

    # Actioned cluster c2 stays actioned when reviewed
    r_acc = client.post(
        f"/api/v1/clusters/{ids['c2']}/reviews",
        headers={"Authorization": f"Bearer {bhopal_tok}"},
        json={"decision": "rejected"},
    )
    assert r_acc.status_code == 200
    cl2 = temp_db.query(Cluster).filter(Cluster.id == ids["c2"]).one()
    assert cl2.status == "actioned"

    # Audit log has actor and no note text
    audits = temp_db.query(AuditLog).filter(AuditLog.action == "cluster.review.created").all()
    assert len(audits) == 2
    assert all("note" not in a.output_snapshot for a in audits)

    # After a review, POST /pipeline/run returns 409 PROTECTED_CLUSTERS_EXIST
    r_pipe = client.post("/api/v1/pipeline/run", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r_pipe.status_code == 409
    assert r_pipe.json()["code"] == "PROTECTED_CLUSTERS_EXIST"
