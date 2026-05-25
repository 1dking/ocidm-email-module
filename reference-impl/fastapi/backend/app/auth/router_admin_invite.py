"""Admin invite endpoint.

Per Ambiguity K (router split): the module owns the invite send
(template render + SMTP) and the response shape (Rule 11 — invite_link
always present). Consumer code owns invite token issuance + the
acceptance flow (where new users complete signup).

This reference shows the send-side wiring. invite_link generation
uses a stub generator; replace with your consumer's token logic.
"""
from __future__ import annotations

import logging
import secrets
import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.config import Settings
from app.dependencies import get_db, require_role
from app.email.renderer import render_email
from app.email.schemas import AdminInviteRequest
from app.email.service import resolve_smtp_config, send_email

logger = logging.getLogger(__name__)

router = APIRouter()


def _settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", Settings.from_env())


def _generate_invite_token() -> str:
    """Stub. Consumer projects implement real invite token issuance —
    typically a JWT signed with the app secret, or a DB-backed token
    in an invite_tokens table. The module just emails whatever token
    string the consumer provides.

    Per Rule 9, if your consumer DB-stores invite tokens, store the
    SHA-256 hash and email the plaintext.
    """
    return secrets.token_urlsafe(32)


@router.post("/admin/users", status_code=201)
async def admin_create_user_invite(
    body: AdminInviteRequest,
    admin: Annotated[User, Depends(require_role(["admin"]))],
    db: Annotated[AsyncSession, Depends(get_db)],
    request: Request,
) -> dict:
    """Create a user + optionally email them an invite link.

    Per Rule 11 the response ALWAYS contains invite_link, regardless of
    email send status, so the admin has a manual fallback.

    Per Rule 3 the email send failure NEVER fails user creation —
    the user row commits before the send attempt.
    """
    # Consumer projects own User creation. The reference port stubs it
    # — replace with your consumer's create_user logic that inserts
    # a row with the right RLS / org-membership context.
    user = User(
        id=uuid.uuid4(),
        email=body.email,
        full_name=body.full_name,
        is_active=False,  # gated on invite accept
        is_admin=False,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.commit()

    settings = _settings(request)
    plaintext_token = _generate_invite_token()
    base_url = settings.app_base_url.rstrip("/")
    invite_url = f"{base_url}/invite/{plaintext_token}"

    response: dict = {
        "user_id": str(user.id),
        "email": user.email,
        "invite_link": invite_url,  # Rule 11: always present
        "email_send_attempted": False,
        "email_sent": False,
    }

    if not body.send_invite:
        return {"data": response}

    response["email_send_attempted"] = True

    try:
        smtp_config = await resolve_smtp_config(db, admin, None)
        subject, html_body = await render_email(
            db,
            "admin_invite",
            admin.id,
            invitee_name=user.full_name or user.email,
            inviter_name=admin.full_name or admin.email,
            organization_name="",  # consumer wires org context
            invite_url=invite_url,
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
        response["email_sent"] = True
    except Exception as exc:
        # Rule 3 + Rule 11: log, don't raise. invite_link already in
        # the response so the admin can DIY.
        logger.warning(
            "admin_invite.email_send_failed user_id=%s err=%s",
            user.id, str(exc)[:200],
        )

    return {"data": response}
