"""Email-channel notification dispatcher (Pattern A: code handlers).

Per /spec/flows/notification-channel.md, two patterns are valid for
the email channel:

  - Pattern A (this file): code handlers. Each event_slug maps to a
    template_slug + context builder via a Python dict. Adding an event
    requires a code change + deploy. Simpler at small scale (≤ ~10
    event types), discoverable in source, type-checkable.

  - Pattern B (not implemented here): registry table. The
    notification_events table maps event_slug → default_template_slug.
    Better at larger scale or when non-engineers want to manage the
    event catalog. The optional schema is in /spec/schema.sql.

⚠ NOT THE OSM SOURCE: OSM's notifications/dispatch.py creates in-app
Notification rows and pushes via WebSocket — that's the in-app
channel, not the email channel. The email-channel logic in OSM lives
in notifications/service.py:_send_email_notification, which is
product-specific (per-user preferences, in-app + email + push fan-out,
SMS-to-cell). This module ships a clean Pattern A reference that
exercises only the email side; consumer projects wire in their own
preferences + multi-channel fan-out.

Bound rules:
  - Rule 3: any send failure is logged + swallowed. The caller's
    primary operation (user comment, password change, etc.) succeeds
    regardless.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.config import Settings
from app.email.renderer import render_email
from app.email.service import resolve_smtp_config, send_email

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Event → template mapping
# ---------------------------------------------------------------------------
# A handler takes the event context dict and returns:
#   {"template_slug": str, "render_ctx": dict}
# The dispatcher merges render_ctx with brand + recipient and calls
# render_email + send_email.

EventHandler = Callable[[dict[str, Any], Settings], dict[str, Any]]


def _password_changed_handler(ctx: dict[str, Any], settings: Settings) -> dict[str, Any]:
    return {
        "template_slug": "password_changed",
        "render_ctx": {
            "user_name": ctx.get("user_name", ""),
            "changed_at": ctx.get(
                "changed_at",
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            ),
            "product_name": settings.brand_product_name,
            "support_email": settings.brand_support_email,
        },
    }


def _user_registered_handler(ctx: dict[str, Any], settings: Settings) -> dict[str, Any]:
    return {
        "template_slug": "welcome",
        "render_ctx": {
            "user_name": ctx.get("user_name", ""),
            "user_email": ctx.get("user_email", ""),
            "login_url": ctx.get("login_url", f"{settings.app_base_url}/login"),
            "onboarding_url": ctx.get(
                "onboarding_url", f"{settings.app_base_url}/dashboard"
            ),
            "product_name": settings.brand_product_name,
            "support_email": settings.brand_support_email,
        },
    }


def _generic_notification_handler(ctx: dict[str, Any], settings: Settings) -> dict[str, Any]:
    """Fallback for events that don't have a dedicated handler.
    Uses the generic_notification template; caller supplies event_title +
    event_body + optional action_url/action_label."""
    return {
        "template_slug": "generic_notification",
        "render_ctx": {
            "user_name": ctx.get("user_name", ""),
            "event_title": ctx.get("event_title", "Notification"),
            "event_body": ctx.get("event_body", ""),
            "action_url": ctx.get("action_url"),
            "action_label": ctx.get("action_label", "Open in app"),
            "type_label": ctx.get("type_label", "notifications"),
            "preferences_url": ctx.get(
                "preferences_url", f"{settings.app_base_url}/settings"
            ),
            "product_name": settings.brand_product_name,
        },
    }


EVENT_HANDLERS: dict[str, EventHandler] = {
    "user.password_changed": _password_changed_handler,
    "user.registered": _user_registered_handler,
    # Default fallback for any unregistered event_slug
    "_default": _generic_notification_handler,
}


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------


async def dispatch_to_email(
    db: AsyncSession,
    event_slug: str,
    user_id: uuid.UUID,
    ctx: dict[str, Any],
    settings: Settings,
) -> None:
    """Send a notification email for the given event + user.

    Per Rule 3 this NEVER raises — failure is logged. The caller's
    primary operation must succeed regardless of email-channel result.

    Consumer projects with multi-channel fan-out (in-app + email +
    push + SMS) typically wrap this in a per-channel dispatch that
    checks notification_preferences first.
    """
    handler = EVENT_HANDLERS.get(event_slug, EVENT_HANDLERS["_default"])

    user_result = await db.execute(select(User).where(User.id == user_id))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        logger.info(
            "dispatch.email_skipped_no_user user_id=%s event=%s",
            user_id, event_slug,
        )
        return

    # Inject the recipient + a sensible user_name if the caller didn't
    # set one explicitly.
    enriched_ctx = {
        "user_name": user.full_name or user.email,
        **ctx,
    }
    spec = handler(enriched_ctx, settings)

    try:
        smtp_config = await resolve_smtp_config(db, user, None)
        subject, html_body = await render_email(
            db,
            spec["template_slug"],
            user.id,
            **spec["render_ctx"],
            year=datetime.now(timezone.utc).year,
        )
        await send_email(smtp_config, to=user.email, subject=subject, html_body=html_body)
        logger.info(
            "dispatch.email_sent user_id=%s event=%s template=%s",
            user.id, event_slug, spec["template_slug"],
        )
    except Exception as exc:
        logger.exception(
            "dispatch.email_failed user_id=%s event=%s err=%s",
            user.id, event_slug, exc,
        )
