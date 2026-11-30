"""make phase 5 cluster fields nullable

Revision ID: 0002_nullable_cluster_phase5_fields
Revises: 0001_initial_schema
Create Date: 2026-11-30 17:10:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_nullable_cluster_phase5_fields"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("clusters") as batch_op:
        batch_op.alter_column("repeat_rate", existing_type=sa.Float(), nullable=True)
        batch_op.alter_column("reopen_rate", existing_type=sa.Float(), nullable=True)
        batch_op.alter_column(
            "fast_close_return_rate", existing_type=sa.Float(), nullable=True
        )
        batch_op.alter_column("root_cause_code", existing_type=sa.String(), nullable=True)
        batch_op.alter_column("confidence", existing_type=sa.Float(), nullable=True)
        batch_op.alter_column("source", existing_type=sa.String(), nullable=True)
        batch_op.alter_column("summary", existing_type=sa.String(), nullable=True)
        batch_op.alter_column("evidence_ids", existing_type=sa.JSON(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("clusters") as batch_op:
        batch_op.alter_column("evidence_ids", existing_type=sa.JSON(), nullable=False)
        batch_op.alter_column("summary", existing_type=sa.String(), nullable=False)
        batch_op.alter_column("source", existing_type=sa.String(), nullable=False)
        batch_op.alter_column("confidence", existing_type=sa.Float(), nullable=False)
        batch_op.alter_column("root_cause_code", existing_type=sa.String(), nullable=False)
        batch_op.alter_column(
            "fast_close_return_rate", existing_type=sa.Float(), nullable=False
        )
        batch_op.alter_column("reopen_rate", existing_type=sa.Float(), nullable=False)
        batch_op.alter_column("repeat_rate", existing_type=sa.Float(), nullable=False)
