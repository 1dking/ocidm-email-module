"""email_template_overrides

Revision ID: 002_email_template_overrides
Revises: 001_smtp_configs
Create Date: 2026-05-25

Lifted from OSM y5z6a7b8c9d0_add_email_template_overrides.py with
column types normalized to module conventions. Spec column name
`template_key` retained for OSM-port compatibility.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "002_email_template_overrides"
down_revision = "001_smtp_configs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_template_overrides",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("template_key", sa.String(50), nullable=False),
        sa.Column("subject_override", sa.String(255), nullable=True),
        sa.Column("body_override", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "user_id", "template_key",
            name="uq_email_template_overrides_user_template",
        ),
    )
    op.create_index(
        "idx_email_template_overrides_user",
        "email_template_overrides",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "idx_email_template_overrides_user", table_name="email_template_overrides"
    )
    op.drop_table("email_template_overrides")
