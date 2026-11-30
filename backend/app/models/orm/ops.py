import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.models.db import Base


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    action: Mapped[str] = mapped_column(String, nullable=False)
    entity: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    input_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    output_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        Index("ix_audit_log_timestamp", "timestamp"),
        Index("ix_audit_log_entity_entity_id", "entity", "entity_id"),
    )


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    triggered_by: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id"), nullable=False
    )
    complaints_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clusters_written: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding_method: Mapped[str] = mapped_column(String, nullable=False)
    llm_clusters: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rules_clusters: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    library_versions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'completed', 'failed')",
            name="ck_pipeline_runs_status",
        ),
        CheckConstraint(
            "embedding_method IN ('model', 'tfidf')",
            name="ck_pipeline_runs_embedding_method",
        ),
        CheckConstraint(
            "complaints_processed >= 0",
            name="ck_pipeline_runs_complaints_processed",
        ),
        CheckConstraint(
            "clusters_written >= 0",
            name="ck_pipeline_runs_clusters_written",
        ),
        CheckConstraint(
            "llm_clusters >= 0",
            name="ck_pipeline_runs_llm_clusters",
        ),
        CheckConstraint(
            "rules_clusters >= 0",
            name="ck_pipeline_runs_rules_clusters",
        ),
        Index("ix_pipeline_runs_started_at", "started_at"),
    )
