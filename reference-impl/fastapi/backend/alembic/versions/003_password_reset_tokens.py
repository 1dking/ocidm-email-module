"""password_reset_tokens (with Rule 9 fix)

Revision ID: 003_password_reset_tokens
Revises: 002_email_template_overrides
Create Date: 2026-05-25

⚠ RULE 9 FIX vs OSM SOURCE:
OSM's source migration (x4y5z6a7b8c9_add_password_reset_tokens.py)
creates the table with a `token` column storing the PLAINTEXT token.
The Email Module spec mandates SHA-256 hash storage. This migration
creates the column as `token_hash` instead.

Consumers porting from OSM source must follow the migration documented
in /spec/flows/password-reset.md "Migration: OSM → spec":
  1. ALTER TABLE password_reset_tokens ADD COLUMN token_hash VARCHAR(128)
  2. UPDATE password_reset_tokens SET used_at = NOW() WHERE used_at IS NULL
     (invalidate all live tokens — do NOT backfill from plaintext)
  3. Deploy app code that writes token_hash + reads via hash lookup
  4. ALTER TABLE password_reset_tokens DROP COLUMN token (after one TTL cycle)
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "003_password_reset_tokens"
down_revision = "002_email_template_overrides"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        # Rule 9: stores SHA-256 hex digest of the plaintext token.
        # The plaintext NEVER reaches the database.
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True),
            nullable=False, server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "idx_password_reset_tokens_hash",
        "password_reset_tokens",
        ["token_hash"],
    )
    op.create_index(
        "idx_password_reset_tokens_user_active",
        "password_reset_tokens",
        ["user_id", "created_at"],
        postgresql_where=sa.text("used_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_index(
        "idx_password_reset_tokens_user_active",
        table_name="password_reset_tokens",
    )
    op.drop_index(
        "idx_password_reset_tokens_hash", table_name="password_reset_tokens"
    )
    op.drop_table("password_reset_tokens")
