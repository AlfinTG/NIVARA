import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ref_hash: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("departments.id"), nullable=False
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("categories.id"), nullable=False
    )
    text_redacted: Mapped[str] = mapped_column(String(5000), nullable=False)
    language: Mapped[str] = mapped_column(String, nullable=False)
    district: Mapped[str] = mapped_column(String, nullable=False)
    block: Mapped[str | None] = mapped_column(String, nullable=True)
    ward: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    reopen_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    citizen_feedback: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cluster_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("clusters.id"), nullable=True
    )
    is_repeat: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        CheckConstraint(
            "language IN ('hi', 'en', 'mixed')",
            name="ck_complaints_language",
        ),
        CheckConstraint(
            "status IN ('open', 'closed', 'reopened')",
            name="ck_complaints_status",
        ),
        CheckConstraint(
            "closed_at IS NULL OR closed_at >= created_at",
            name="ck_complaints_closed_after_created",
        ),
        CheckConstraint(
            "reopen_count >= 0",
            name="ck_complaints_reopen_count",
        ),
        CheckConstraint(
            "citizen_feedback IS NULL OR (citizen_feedback >= 1 AND citizen_feedback <= 5)",
            name="ck_complaints_feedback",
        ),
        Index(
            "ix_complaints_dept_cat_ward_created",
            "department_id",
            "category_id",
            "ward",
            "created_at",
        ),
        Index("ix_complaints_cluster_id", "cluster_id"),
        Index("ix_complaints_status", "status"),
    )
