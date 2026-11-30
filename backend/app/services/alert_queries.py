"""DB-layer alert query and acknowledge service.

Kept separate from services/alerts.py which is a pure (no-DB) rules engine.
"""

from __future__ import annotations

import uuid

from sqlalchemy import exists
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.enums import UserRole
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.users import User
from app.models.orm.workflow import Alert
from app.models.schemas.alerts import AcknowledgeResponse, AlertItem, AlertListResponse
from app.services.audit import build_audit_entry


def _officer_alert_exists_filter(district: str):
    """EXISTS subquery: alert is in scope if cluster has a complaint in this district."""
    return exists().where(
        Alert.cluster_id == Cluster.id,
        exists().where(
            Complaint.cluster_id == Cluster.id,
            Complaint.district == district,
        ),
    )


def _alert_in_scope(query, user: User):
    """
    Scope alert query by user role.

    Officers: alerts whose cluster has ≥1 complaint in officer.district_scope
              (EXISTS subquery via Complaint.district, not Alert.district).
    Supervisors: all alerts — users table has no department field, this is a
                 known limitation documented in docs §11.
    Admins: unrestricted (read-only on acknowledge).
    """
    if user.role == UserRole.ADMIN.value:
        return query
    if user.role == UserRole.OFFICER.value:
        if not user.district_scope:
            raise AppError(
                code="FORBIDDEN",
                message="Officer has no district scope",
                status_code=403,
            )
        return query.join(Cluster, Alert.cluster_id == Cluster.id).filter(
            exists().where(
                Complaint.cluster_id == Cluster.id,
                Complaint.district == user.district_scope,
            )
        )
    if user.role == UserRole.SUPERVISOR.value:
        # No department_id on alerts or in users table for supervisor — return all.
        return query
    raise AppError(code="FORBIDDEN", message="Invalid role scope", status_code=403)


def list_alerts(
    db: Session,
    user: User,
    *,
    limit: int = 50,
    offset: int = 0,
) -> AlertListResponse:
    """Return paginated, role-scoped alerts. Never returns complaint text."""
    query = db.query(Alert)
    query = _alert_in_scope(query, user)
    total = query.count()
    rows = (
        query.order_by(Alert.created_at.desc(), Alert.id.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    items = [
        AlertItem(
            id=row.id,
            cluster_id=row.cluster_id,
            type=row.type,
            severity=row.severity,
            created_at=row.created_at,
            acknowledged=row.acknowledged,
        )
        for row in rows
    ]
    return AlertListResponse(items=items, total=total, limit=limit, offset=offset)


def acknowledge_alert(
    db: Session,
    alert_id: uuid.UUID,
    user: User,
) -> AcknowledgeResponse:
    """
    Idempotent acknowledge. Officers may only acknowledge alerts in their district.
    Writes an audit row on first acknowledge. Admins cannot acknowledge.
    """
    if user.role == UserRole.ADMIN.value:
        raise AppError(
            code="FORBIDDEN",
            message="Admins cannot acknowledge alerts",
            status_code=403,
        )

    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if alert is None:
        raise AppError(code="NOT_FOUND", message="Alert not found", status_code=404)

    # Scope check for officers
    if user.role == UserRole.OFFICER.value:
        if not user.district_scope:
            raise AppError(
                code="FORBIDDEN",
                message="Officer has no district scope",
                status_code=403,
            )
        in_scope = (
            db.query(Complaint)
            .filter(
                Complaint.cluster_id == alert.cluster_id,
                Complaint.district == user.district_scope,
            )
            .first()
        )
        if in_scope is None:
            raise AppError(
                code="FORBIDDEN",
                message="Alert is not in your district scope",
                status_code=403,
            )

    already = alert.acknowledged
    if not already:
        alert.acknowledged = True
        audit = build_audit_entry(
            action="alert.acknowledge",
            entity="alert",
            entity_id=str(alert.id),
            actor_id=user.id,
            output_snapshot={
                "alert_id": str(alert.id),
                "alert_type": alert.type,
                "severity": alert.severity,
                "acknowledged": True,
            },
        )
        db.add(audit)
        db.commit()
    else:
        db.refresh(alert)

    return AcknowledgeResponse(
        id=alert.id,
        acknowledged=alert.acknowledged,
        already_acknowledged=already,
    )


def get_unacknowledged_alert_count(db: Session, user: User) -> int:
    """Count unacknowledged alerts in scope (for Overview side panel)."""
    query = db.query(Alert).filter(Alert.acknowledged.is_(False))
    query = _alert_in_scope(query, user)
    return query.count()
