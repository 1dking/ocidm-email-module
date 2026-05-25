"""Password reset flow — token issuance + verification + email send.

⚠ RULE 9 FIX APPLIED AT EXTRACTION:

OSM's source (commit 3180bb5) stored the plaintext token in
password_reset_tokens.token. The Email Module spec mandates SHA-256
hashes are stored, never plaintext (SECURITY.md Rule 9). This
reference implementation generates a plaintext token, EMAILS it to
the user, and stores ONLY the SHA-256 hash via auth.utils_tokens.hash_token.
On confirm, the submitted token is hashed and compared. The plaintext
never reaches the DB.

Consumers porting from OSM source rather than this spec must follow
the migration in /spec/flows/password-reset.md "Migration: OSM → spec".

Security posture inherited from OSM (unchanged):
- /request endpoint ALWAYS returns 200 regardless of whether the email
  matches a real user (Rule 5 — no enumeration).
- Tokens are 64-byte urlsafe (cryptographically random), single-use,
  expire after 1 hour (Rule 4).
- Rate limit: 3 reset requests per EMAIL per hour (Rule 6 — IP-based
  limiting is unreliable behind proxies).
- Confirm invalidates ALL sibling reset tokens AND ALL refresh tokens
  for the user (Rule 7).
- Email send wrapped in try/except — failure logged, not raised (Rule 3).

Carried-forward concern from OSM (deferred): timing-safe response.
The unknown-email branch returns immediately while the user-found
branch does DB writes + SMTP send. A patient attacker can distinguish
responses by latency, partially defeating Rule 5. Rate limit
(3/hr/email) bounds the attack rate. v1.0 hardening (deferred): always
issue token + always attempt send (to /dev/null mailbox for unknown
emails — wasteful but timing-flat).
"""
from __future__ import annotations

import logging
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models_tokens import PasswordResetToken, RefreshToken
from app.auth.user_stub import User
from app.auth.utils_tokens import hash_password, hash_token
from app.config import Settings
from app.core.exceptions import RateLimitError, ValidationError

logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(hours=1)
RESET_RATE_LIMIT = 3
RESET_RATE_WINDOW_SECONDS = 3600  # 1 hour

# In-memory rate-limit store: email -> [timestamps within window].
# Single-process. For multi-worker deployments, swap to redis or a DB-
# backed counter. The bound is small for v0.1.0 (admin-only platforms),
# so a dict is fine.
_reset_attempts: dict[str, list[float]] = {}


def _check_email_rate_limit(email: str) -> None:
    """Rule 6: rate limit by email, not IP. Raise on 4th attempt within
    the hour window."""
    now = time.monotonic()
    cutoff = now - RESET_RATE_WINDOW_SECONDS

    history = _reset_attempts.get(email, [])
    history = [t for t in history if t >= cutoff]

    if len(history) >= RESET_RATE_LIMIT:
        raise RateLimitError(
            "Too many password reset requests for this email. "
            "Please try again later."
        )

    history.append(now)
    _reset_attempts[email] = history


def _generate_token() -> str:
    """64-byte urlsafe token. The PLAINTEXT goes in the email; the
    HASH goes in the DB (Rule 9)."""
    return secrets.token_urlsafe(64)


async def request_password_reset(
    db: AsyncSession,
    email: str,
    settings: Settings,
) -> None:
    """Issue a reset token if the email maps to an active user, then
    send the reset email. Silently no-ops for unknown emails so the
    API surface never reveals whether an account exists (Rule 5).

    Rate limit happens BEFORE the user lookup so an attacker can't
    bypass it by churning email variants — and because the limit is
    per-email, hitting it on a fake address can't lock out a real one.
    """
    normalized = email.strip().lower()
    _check_email_rate_limit(normalized)

    result = await db.execute(select(User).where(User.email == normalized))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        logger.info(
            "password_reset.request unknown_or_inactive email=%s — silent no-op",
            normalized,
        )
        return

    # Rule 7 applied at issue-time: mark any existing live tokens as
    # used so a fresh request supersedes prior ones. Otherwise an
    # attacker who got an older link could redeem it during the 1hr
    # window of a new request.
    await db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(timezone.utc))
    )

    # Rule 9: generate plaintext, hash for storage, email the plaintext.
    plaintext_token = _generate_token()
    token_hash = hash_token(plaintext_token)
    expires = datetime.now(timezone.utc) + TOKEN_TTL

    record = PasswordResetToken(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires,
    )
    db.add(record)
    await db.commit()

    # Rule 3: send wrapped in try/except. The user already saw 200 from
    # the API; if the email never arrives they can simply request again.
    try:
        await _send_reset_email(db, user, plaintext_token, settings)
    except Exception as exc:
        logger.exception(
            "password_reset.email_send_failed user_id=%s err=%s",
            user.id, exc,
        )


async def _send_reset_email(
    db: AsyncSession,
    user: User,
    plaintext_token: str,
    settings: Settings,
) -> None:
    """Render password_reset template and dispatch via the user's SMTP
    config (or system default). The token in the URL is PLAINTEXT;
    the DB stores the hash."""
    from app.email.renderer import render_email
    from app.email.service import resolve_smtp_config, send_email

    smtp_config = await resolve_smtp_config(db, user, None)

    reset_url = (
        f"{settings.public_base_url.rstrip('/')}"
        f"/auth/password-reset/confirm/{plaintext_token}"
    )

    subject, html_body = await render_email(
        db,
        "password_reset",
        user.id,
        user_name=user.full_name or user.email,
        reset_url=reset_url,
        expires_in="1 hour",
        product_name=settings.brand_product_name,
        support_email=settings.brand_support_email,
        year=datetime.now(timezone.utc).year,
    )

    await send_email(
        smtp_config,
        to=user.email,
        subject=subject,
        html_body=html_body,
    )


async def confirm_password_reset(
    db: AsyncSession,
    submitted_token: str,
    new_password: str,
    settings: Settings,
) -> dict:
    """Validate the submitted token, update the password, and return a
    fresh auth token pair for auto-login. Raises ValidationError for
    any invalid / expired / used token — the UI surfaces a single
    generic 'this link is no longer valid' message rather than
    distinguishing cases.

    Rule 9: the submitted plaintext token is hashed before lookup.
    The DB never sees the plaintext.
    """
    submitted_hash = hash_token(submitted_token)
    result = await db.execute(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == submitted_hash
        )
    )
    record = result.scalar_one_or_none()
    if record is None:
        raise ValidationError("Invalid or expired reset link.")

    if record.used_at is not None:
        raise ValidationError("This reset link has already been used.")

    expires_at = record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise ValidationError("This reset link has expired.")

    user_result = await db.execute(select(User).where(User.id == record.user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise ValidationError("Invalid or expired reset link.")

    user.hashed_password = hash_password(new_password)
    record.used_at = datetime.now(timezone.utc)

    # Rule 7: invalidate sibling reset tokens + refresh tokens.
    # Sibling reset tokens: every other in-flight reset link for this
    # account is dead. Refresh tokens: a password reset implies
    # "log me out everywhere" — kill all active sessions.
    await db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != record.id,
            PasswordResetToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(timezone.utc))
    )
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked.is_(False),
        )
        .values(revoked=True)
    )

    await db.commit()

    # Fire password_changed email (Rule 7 fire site). Wrapped in
    # try/except per Rule 3.
    try:
        from app.email.renderer import render_email
        from app.email.service import resolve_smtp_config, send_email

        smtp_config = await resolve_smtp_config(db, user, None)
        subject, html_body = await render_email(
            db,
            "password_changed",
            user.id,
            user_name=user.full_name or user.email,
            changed_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            product_name=settings.brand_product_name,
            support_email=settings.brand_support_email,
            year=datetime.now(timezone.utc).year,
        )
        await send_email(smtp_config, to=user.email, subject=subject, html_body=html_body)
    except Exception as exc:
        logger.exception(
            "password_reset.password_changed_email_failed user_id=%s err=%s",
            user.id, exc,
        )

    # Consumer projects own session issuance — the module returns
    # success and lets the caller mint tokens via its own auth utils.
    # See /reference-impl/fastapi/README.md "Session issuance" section.
    return {
        "ok": True,
        "user_id": str(user.id),
    }
