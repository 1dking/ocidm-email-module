"""Token models extracted from OSM auth/models.py.

CHANGES VS OSM (Rule 9 fix applied during extraction):

OSM's PasswordResetToken stores the plaintext token in a column named
`token`. The Email Module spec (SECURITY.md Rule 9) mandates that the
SHA-256 hash is stored, never the plaintext.

This module ships PasswordResetToken with a `token_hash` column. The
plaintext token is generated, emailed to the user, and immediately
hashed for storage. On confirm, the submitted token is hashed and
compared. The plaintext never touches the database.

OSM-direct consumers porting from OSM source must follow the migration
documented in /spec/flows/password-reset.md "Migration: OSM → spec".

RefreshToken is included for reference — Rule 7 (confirm-time
invalidation of all active refresh tokens) requires the module to know
the shape of the consumer's refresh-token storage. Consumer projects
that already have a refresh-token model can ignore this stub.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # SHA-256 hex of the plaintext token (Rule 9). NEVER the plaintext.
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RefreshToken(Base):
    """Reference shape. Consumer projects with their own refresh-token
    storage should use that — the module just needs to be able to
    revoke active refresh tokens during password-reset confirm (Rule 7).

    If your consumer uses a different name or column shape, write the
    Rule-7 invalidation against your own model and ignore this class.
    """

    __tablename__ = "refresh_tokens"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
