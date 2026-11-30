import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


class Cluster(Base):
    __tablename__ = "clusters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    department_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("departments.id"), nullable=False
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("categories.id"), nullable=False
    )
    district: Mapped[str | None] = mapped_column(String, nullable=True)
    block: Mapped[str | None] = mapped_column(String, nullable=True)
    ward: Mapped[str | None] = mapped_column(String, nullable=True)
    location_level: Mapped[str] = mapped_column(String, nullable=False)
    location_share: Mapped[float] = mapped_column(Float, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    repeat_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    reopen_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    fast_close_return_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    root_cause_code: Mapped[str | None] = mapped_column(
        String, ForeignKey("root_causes.code"), nullable=True
    )
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str | None] = mapped_column(String, nullable=True)
    summary: Mapped[str | None] = mapped_column(String, nullable=True)
    evidence_ids: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        CheckConstraint("size >= 3", name="ck_clusters_size"),
        CheckConstraint(
            "location_level IN ('ward', 'block', 'district')",
            name="ck_clusters_location_level",
        ),
        CheckConstraint(
            "location_share >= 0.0 AND location_share <= 1.0",
            name="ck_clusters_location_share",
        ),
        CheckConstraint(
            "repeat_rate >= 0.0 AND repeat_rate <= 1.0",
            name="ck_clusters_repeat_rate",
        ),
        CheckConstraint(
            "reopen_rate >= 0.0 AND reopen_rate <= 1.0",
            name="ck_clusters_reopen_rate",
        ),
        CheckConstraint(
            "fast_close_return_rate >= 0.0 AND fast_close_return_rate <= 1.0",
            name="ck_clusters_fast_close_rate",
        ),
        CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="ck_clusters_confidence",
        ),
        CheckConstraint(
            "source IN ('llm', 'rules')",
            name="ck_clusters_source",
        ),
        CheckConstraint(
            "status IN ('new', 'reviewed', 'actioned', 'resolved')",
            name="ck_clusters_status",
        ),
        Index("ix_clusters_root_cause_code", "root_cause_code"),
        Index("ix_clusters_last_seen", "last_seen"),
        Index("ix_clusters_dept_district", "department_id", "district"),
    )
