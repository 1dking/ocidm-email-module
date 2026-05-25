"""Password reset HTTP endpoints.

Per Ambiguity K (router split): OSM's auth/router.py was a single
828-line file containing register / login / refresh / logout / reset /
admin-invite. The module extracts only the reset endpoints here.
Consumer auth (register / login / refresh / logout) stays in the
consumer's own router.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.password_reset import confirm_password_reset, request_password_reset
from app.config import Settings
from app.core.exceptions import RateLimitError
from app.dependencies import get_db
from app.email.schemas import PasswordResetConfirm, PasswordResetRequest

router = APIRouter()


def _settings(request: Request) -> Settings:
    """Lazily read settings from app state — consumer projects
    typically attach Settings to app.state during startup."""
    return getattr(request.app.state, "settings", Settings.from_env())


@router.post("/password-reset/request")
async def password_reset_request_endpoint(
    body: PasswordResetRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    request: Request,
) -> dict:
    """Trigger a password reset email. Always returns 200 to prevent
    account enumeration (Rule 5) — the response is identical whether or
    not the email maps to a real user.

    Rate limit exceptions DO propagate (returns 429) — this is not an
    enumeration oracle because the limit is per-email regardless of
    whether the email is registered.
    """
    try:
        await request_password_reset(db, body.email, _settings(request))
    except RateLimitError:
        raise
    return {
        "data": {
            "message": (
                "If an account exists for that email, a reset link has "
                "been sent."
            )
        }
    }


@router.post("/password-reset/confirm")
async def password_reset_confirm_endpoint(
    body: PasswordResetConfirm,
    db: Annotated[AsyncSession, Depends(get_db)],
    request: Request,
) -> dict:
    """Validate a reset token, set the new password, and return ok.

    The module's confirm_password_reset returns {ok, user_id}; consumer
    projects mint their own access + refresh tokens after this returns
    and respond to the caller with the full token pair for auto-login.
    See /reference-impl/fastapi/README.md "Session issuance" section.
    """
    result = await confirm_password_reset(
        db, body.token, body.new_password, _settings(request)
    )
    return {"data": result}
