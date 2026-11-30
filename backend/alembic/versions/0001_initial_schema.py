"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-30 16:15:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. departments
    op.create_table(
        "departments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    # 2. categories
    op.create_table(
        "categories",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # 3. service_standards
    op.create_table(
        "service_standards",
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("standard_days", sa.Integer(), nullable=False),
        sa.CheckConstraint("standard_days > 0", name="ck_service_standards_days"),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.PrimaryKeyConstraint("category_id"),
    )

    # 4. root_causes
    op.create_table(
        "root_causes",
        sa.Column("code", sa.String(), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("code"),
    )

    # 5. users
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("district_scope", sa.String(), nullable=True),
        sa.Column("department_scope", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.CheckConstraint(
            "role IN ('officer', 'supervisor', 'admin')",
            name="ck_users_role",
        ),
        sa.CheckConstraint(
            "(role = 'officer' AND district_scope IS NOT NULL AND department_scope IS NULL) OR "
            "(role = 'supervisor' AND department_scope IS NOT NULL AND district_scope IS NULL) OR "
            "(role = 'admin' AND district_scope IS NULL AND department_scope IS NULL)",
            name="ck_users_role_scope",
        ),
        sa.ForeignKeyConstraint(["department_scope"], ["departments.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # 6. clusters
    op.create_table(
        "clusters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("district", sa.String(), nullable=True),
        sa.Column("block", sa.String(), nullable=True),
        sa.Column("ward", sa.String(), nullable=True),
        sa.Column("location_level", sa.String(), nullable=False),
        sa.Column("location_share", sa.Float(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("repeat_rate", sa.Float(), nullable=False),
        sa.Column("reopen_rate", sa.Float(), nullable=False),
        sa.Column("fast_close_return_rate", sa.Float(), nullable=False),
        sa.Column("root_cause_code", sa.String(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("summary", sa.String(), nullable=False),
        sa.Column("evidence_ids", sa.JSON(), nullable=False),
        sa.Column("first_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.CheckConstraint("size >= 3", name="ck_clusters_size"),
        sa.CheckConstraint(
            "location_level IN ('ward', 'block', 'district')",
            name="ck_clusters_location_level",
        ),
        sa.CheckConstraint(
            "location_share >= 0.0 AND location_share <= 1.0",
            name="ck_clusters_location_share",
        ),
        sa.CheckConstraint(
            "repeat_rate >= 0.0 AND repeat_rate <= 1.0",
            name="ck_clusters_repeat_rate",
        ),
        sa.CheckConstraint(
            "reopen_rate >= 0.0 AND reopen_rate <= 1.0",
            name="ck_clusters_reopen_rate",
        ),
        sa.CheckConstraint(
            "fast_close_return_rate >= 0.0 AND fast_close_return_rate <= 1.0",
            name="ck_clusters_fast_close_rate",
        ),
        sa.CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="ck_clusters_confidence",
        ),
        sa.CheckConstraint(
            "source IN ('llm', 'rules')",
            name="ck_clusters_source",
        ),
        sa.CheckConstraint(
            "status IN ('new', 'reviewed', 'actioned', 'resolved')",
            name="ck_clusters_status",
        ),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.ForeignKeyConstraint(["root_cause_code"], ["root_causes.code"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_clusters_root_cause_code", "clusters", ["root_cause_code"])
    op.create_index("ix_clusters_last_seen", "clusters", ["last_seen"])
    op.create_index("ix_clusters_dept_district", "clusters", ["department_id", "district"])

    # 7. complaints
    op.create_table(
        "complaints",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ref_hash", sa.String(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("text_redacted", sa.String(length=5000), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("district", sa.String(), nullable=False),
        sa.Column("block", sa.String(), nullable=True),
        sa.Column("ward", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("reopen_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("citizen_feedback", sa.Integer(), nullable=True),
        sa.Column("cluster_id", sa.Uuid(), nullable=True),
        sa.Column("is_repeat", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.CheckConstraint("language IN ('hi', 'en', 'mixed')", name="ck_complaints_language"),
        sa.CheckConstraint("status IN ('open', 'closed', 'reopened')", name="ck_complaints_status"),
        sa.CheckConstraint(
            "closed_at IS NULL OR closed_at >= created_at",
            name="ck_complaints_closed_after_created",
        ),
        sa.CheckConstraint("reopen_count >= 0", name="ck_complaints_reopen_count"),
        sa.CheckConstraint(
            "citizen_feedback IS NULL OR (citizen_feedback >= 1 AND citizen_feedback <= 5)",
            name="ck_complaints_feedback",
        ),
        sa.ForeignKeyConstraint(["department_id"], ["departments.id"]),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.ForeignKeyConstraint(["cluster_id"], ["clusters.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ref_hash"),
    )
    op.create_index(
        "ix_complaints_dept_cat_ward_created",
        "complaints",
        ["department_id", "category_id", "ward", "created_at"],
    )
    op.create_index("ix_complaints_cluster_id", "complaints", ["cluster_id"])
    op.create_index("ix_complaints_status", "complaints", ["status"])

    # 8. reviews
    op.create_table(
        "reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cluster_id", sa.Uuid(), nullable=False),
        sa.Column("officer_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(), nullable=False),
        sa.Column("edited_code", sa.String(), nullable=True),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('accepted', 'edited', 'rejected')",
            name="ck_reviews_decision",
        ),
        sa.ForeignKeyConstraint(["cluster_id"], ["clusters.id"]),
        sa.ForeignKeyConstraint(["officer_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["edited_code"], ["root_causes.code"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # 9. interventions
    op.create_table(
        "interventions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cluster_id", sa.Uuid(), nullable=False),
        sa.Column("action_text", sa.String(), nullable=False),
        sa.Column("owner_role", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("baseline_repeat_rate", sa.Float(), nullable=True),
        sa.Column("post_repeat_rate", sa.Float(), nullable=True),
        sa.CheckConstraint(
            "status IN ('proposed', 'accepted', 'in_progress', 'done', 'dropped')",
            name="ck_interventions_status",
        ),
        sa.ForeignKeyConstraint(["cluster_id"], ["clusters.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_interventions_cluster_status", "interventions", ["cluster_id", "status"])

    # 10. alerts
    op.create_table(
        "alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cluster_id", sa.Uuid(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("severity", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acknowledged", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.CheckConstraint(
            "type IN ('spike', 'repeat_surge', 'fast_close_return')",
            name="ck_alerts_type",
        ),
        sa.CheckConstraint(
            "severity IN ('low', 'medium', 'high')",
            name="ck_alerts_severity",
        ),
        sa.ForeignKeyConstraint(["cluster_id"], ["clusters.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # 11. audit_log
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("entity", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("input_hash", sa.String(), nullable=True),
        sa.Column("output_snapshot", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_log_timestamp", "audit_log", ["timestamp"])
    op.create_index("ix_audit_log_entity_entity_id", "audit_log", ["entity", "entity_id"])

    # 12. pipeline_runs
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("triggered_by", sa.Uuid(), nullable=False),
        sa.Column(
            "complaints_processed", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("clusters_written", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("embedding_method", sa.String(), nullable=False),
        sa.Column("llm_clusters", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rules_clusters", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("config_snapshot", sa.JSON(), nullable=False),
        sa.Column("library_versions", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(), nullable=True),
        sa.CheckConstraint(
            "status IN ('running', 'completed', 'failed')",
            name="ck_pipeline_runs_status",
        ),
        sa.CheckConstraint(
            "embedding_method IN ('model', 'tfidf')",
            name="ck_pipeline_runs_embedding_method",
        ),
        sa.CheckConstraint(
            "complaints_processed >= 0",
            name="ck_pipeline_runs_complaints_processed",
        ),
        sa.CheckConstraint(
            "clusters_written >= 0",
            name="ck_pipeline_runs_clusters_written",
        ),
        sa.CheckConstraint("llm_clusters >= 0", name="ck_pipeline_runs_llm_clusters"),
        sa.CheckConstraint("rules_clusters >= 0", name="ck_pipeline_runs_rules_clusters"),
        sa.ForeignKeyConstraint(["triggered_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pipeline_runs_started_at", "pipeline_runs", ["started_at"])


def downgrade() -> None:
    op.drop_index("ix_pipeline_runs_started_at", table_name="pipeline_runs")
    op.drop_table("pipeline_runs")

    op.drop_index("ix_audit_log_entity_entity_id", table_name="audit_log")
    op.drop_index("ix_audit_log_timestamp", table_name="audit_log")
    op.drop_table("audit_log")

    op.drop_table("alerts")

    op.drop_index("ix_interventions_cluster_status", table_name="interventions")
    op.drop_table("interventions")

    op.drop_table("reviews")

    op.drop_index("ix_complaints_status", table_name="complaints")
    op.drop_index("ix_complaints_cluster_id", table_name="complaints")
    op.drop_index("ix_complaints_dept_cat_ward_created", table_name="complaints")
    op.drop_table("complaints")

    op.drop_index("ix_clusters_dept_district", table_name="clusters")
    op.drop_index("ix_clusters_last_seen", table_name="clusters")
    op.drop_index("ix_clusters_root_cause_code", table_name="clusters")
    op.drop_table("clusters")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    op.drop_table("root_causes")
    op.drop_table("service_standards")
    op.drop_table("categories")
    op.drop_table("departments")
