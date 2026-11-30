"""add baseline and post window counts to interventions

Revision ID: 0003_intervention_window_counts
Revises: 0002_nullable_cluster_phase5_fields
Create Date: 2026-11-30 18:38:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_intervention_window_counts"
down_revision: str | None = "0002_nullable_cluster_phase5_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("interventions") as batch_op:
        batch_op.add_column(sa.Column("baseline_window_count", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("post_window_count", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_interventions_baseline_window_count",
            "baseline_window_count IS NULL OR baseline_window_count >= 0",
        )
        batch_op.create_check_constraint(
            "ck_interventions_post_window_count",
            "post_window_count IS NULL OR post_window_count >= 0",
        )


def downgrade() -> None:
    with op.batch_alter_table("interventions") as batch_op:
        batch_op.drop_constraint("ck_interventions_post_window_count", type_="check")
        batch_op.drop_constraint("ck_interventions_baseline_window_count", type_="check")
        batch_op.drop_column("post_window_count")
        batch_op.drop_column("baseline_window_count")
