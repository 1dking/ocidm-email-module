"""smtp_configs

Revision ID: 001_smtp_configs
Revises:
Create Date: 2026-05-25

Surgical lift from OSM initial schema (a7bac2d41f69_initial_schema.py)
— OSM created this table inline with the rest of its initial schema.
Module migration is single-purpose.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "001_smtp_configs"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "smtp_configs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("host", sa.String(255), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False, server_default="587"),
        sa.Column("username", sa.String(255), nullable=False),
        sa.Column("encrypted_password", sa.Text(), nullable=False),
        sa.Column("from_email", sa.String(255), nullable=False),
        sa.Column("from_name", sa.String(255), nullable=False),
        sa.Column("use_tls", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_by",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_smtp_configs_created_by", "smtp_configs", ["created_by"])
    op.create_index(
        "idx_smtp_configs_default",
        "smtp_configs",
        ["created_by", "is_default"],
        postgresql_where=sa.text("is_default = TRUE"),
    )


def downgrade() -> None:
    op.drop_index("idx_smtp_configs_default", table_name="smtp_configs")
    op.drop_index("idx_smtp_configs_created_by", table_name="smtp_configs")
    op.drop_table("smtp_configs")
