"""Admin endpoints for SMTP CRUD + email templates.

Extracted from OSM email/router.py. Dropped:
  - /send-invoice + /send-reminder (OOS, stay in PORTABLE ACCOUNTING MODULE)

Modified:
  - SMTP /test endpoint now reads recipient from the authenticated user
    server-side (Rule 12). OSM accepted `to_email` in the body — the
    module reference removes that field.
  - Authorization swapped from OSM Role enum to user.is_admin from the
    user stub. Consumer projects should re-wire to their own role model.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.dependencies import get_current_user, get_db, require_role

from . import service
from .models import EmailTemplateOverride
from .renderer import get_override, render_email
from .schemas import (
    SmtpConfigCreate,
    SmtpConfigResponse,
    SmtpConfigUpdate,
    TestEmailRequest,
)
from .template_schemas import TEMPLATES, get_schema, template_keys

router = APIRouter()


# ---------------------------------------------------------------------------
# SMTP Config CRUD
# ---------------------------------------------------------------------------


@router.post("/configs", response_model=dict)
async def create_smtp_config(
    data: SmtpConfigCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    config = await service.create_smtp_config(db, data, user)
    return {"data": SmtpConfigResponse.model_validate(config)}


@router.get("/configs", response_model=dict)
async def list_smtp_configs(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    configs = await service.list_smtp_configs(db, user)
    return {"data": [SmtpConfigResponse.model_validate(c) for c in configs]}


@router.get("/configs/{config_id}", response_model=dict)
async def get_smtp_config(
    config_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    config = await service.get_smtp_config(db, config_id, user)
    return {"data": SmtpConfigResponse.model_validate(config)}


@router.put("/configs/{config_id}", response_model=dict)
async def update_smtp_config(
    config_id: uuid.UUID,
    data: SmtpConfigUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    config = await service.update_smtp_config(db, config_id, data, user)
    return {"data": SmtpConfigResponse.model_validate(config)}


@router.delete("/configs/{config_id}", response_model=dict)
async def delete_smtp_config(
    config_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    await service.delete_smtp_config(db, config_id, user)
    return {"data": {"detail": "SMTP config deleted"}}


# ---------------------------------------------------------------------------
# SMTP test send (Rule 12: recipient is always authenticated user)
# ---------------------------------------------------------------------------


@router.post("/test", response_model=dict)
async def send_test_email(
    data: TestEmailRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    """Send the test_email template to the AUTHENTICATED user's email
    address. Recipient is never client-supplied (Rule 12 — prevents
    abuse of the test endpoint as a spam vector).
    """
    smtp_config = await service.get_smtp_config(db, data.smtp_config_id, user)

    subject, html_body = await render_email(
        db,
        "test_email",
        user.id,
        product_name=smtp_config.from_name,
        year=datetime.now(timezone.utc).year,
    )

    await service.send_email(
        smtp_config,
        to=user.email,  # Rule 12: server-controlled
        subject=subject,
        html_body=html_body,
    )
    return {"data": {"detail": f"Test email sent to {user.email}"}}


# ---------------------------------------------------------------------------
# Editable email templates (admin-only)
# ---------------------------------------------------------------------------


class TemplateOverrideBody(BaseModel):
    subject_override: str | None = Field(None, max_length=255)
    body_override: str | None = None


class TemplateTestBody(BaseModel):
    # Rule 12 also applies here: test sends from the templates UI go
    # to the authenticated user. No client-supplied recipient.
    subject_override: str | None = Field(None, max_length=255)
    body_override: str | None = None


def _system_body(template_key: str) -> str:
    """Read the system template source so the editor can pre-fill with
    'Reset to default' content. The Jinja2 file is the source of truth."""
    from pathlib import Path

    tpl_dir = Path(__file__).parent / "templates"
    tpl_file = tpl_dir / f"{template_key}.html"
    if not tpl_file.exists():
        return ""
    return tpl_file.read_text(encoding="utf-8")


def _serialize(key: str, override: EmailTemplateOverride | None) -> dict:
    schema = TEMPLATES[key]
    return {
        "template_key": key,
        "label": schema.get("label", key),
        "description": schema.get("description", ""),
        "default_subject": schema.get("default_subject", ""),
        "variables": schema.get("variables", []),
        "allows_body_override": schema.get("allows_body_override", True),
        "warnings": schema.get("warnings", []),
        "subject_override": override.subject_override if override else None,
        "body_override": override.body_override if override else None,
        "is_customized": bool(
            override is not None
            and (override.subject_override or override.body_override)
        ),
        "system_body": _system_body(key),
    }


@router.get("/templates", response_model=dict)
async def list_email_templates(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    """Return every editable template + the admin's override (if any) +
    schema metadata (variables, warnings, allows_body_override)."""
    rows = await db.execute(
        select(EmailTemplateOverride).where(
            EmailTemplateOverride.user_id == user.id
        )
    )
    by_key = {r.template_key: r for r in rows.scalars().all()}
    return {"data": [_serialize(k, by_key.get(k)) for k in template_keys()]}


@router.get("/templates/{template_key}", response_model=dict)
async def get_email_template(
    template_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    if get_schema(template_key) is None:
        raise HTTPException(status_code=404, detail=f"Unknown template: {template_key}")
    override = await get_override(db, user.id, template_key)
    return {"data": _serialize(template_key, override)}


@router.put("/templates/{template_key}", response_model=dict)
async def upsert_email_template(
    template_key: str,
    body: TemplateOverrideBody,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    """Save (or update) an override row. Empty strings are treated as
    'unset' so the admin can clear one field without deleting the row."""
    schema = get_schema(template_key)
    if schema is None:
        raise HTTPException(status_code=404, detail=f"Unknown template: {template_key}")

    if body.body_override and not schema.get("allows_body_override", True):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Template '{template_key}' does not allow body overrides "
                "(structured content). Use subject_override only."
            ),
        )

    subject_clean = (body.subject_override or "").strip() or None
    body_clean = (body.body_override or "").strip() or None

    override = await get_override(db, user.id, template_key)
    if override is None:
        override = EmailTemplateOverride(
            id=uuid.uuid4(),
            user_id=user.id,
            template_key=template_key,
            subject_override=subject_clean,
            body_override=body_clean,
        )
        db.add(override)
    else:
        override.subject_override = subject_clean
        override.body_override = body_clean

    await db.commit()
    await db.refresh(override)
    return {"data": _serialize(template_key, override)}


@router.delete("/templates/{template_key}", response_model=dict)
async def reset_email_template(
    template_key: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    """Drop the override row → next render falls back to system Jinja2."""
    if get_schema(template_key) is None:
        raise HTTPException(status_code=404, detail=f"Unknown template: {template_key}")
    override = await get_override(db, user.id, template_key)
    if override is not None:
        await db.delete(override)
        await db.commit()
    return {"data": {"detail": "Override removed; system default restored."}}


@router.post("/templates/{template_key}/test", response_model=dict)
async def send_template_test(
    template_key: str,
    body: TemplateTestBody,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_role(["admin"])),
):
    """Render the template (using the admin's saved override OR a draft
    passed in this request) with realistic sample data and send to the
    AUTHENTICATED USER (Rule 12 — never a client-supplied address)."""
    schema = get_schema(template_key)
    if schema is None:
        raise HTTPException(status_code=404, detail=f"Unknown template: {template_key}")

    smtp_config = await service.resolve_smtp_config(db, user, None)
    sample = _sample_variables(template_key, smtp_config.from_name)

    # If the request carried draft override fields, temporarily persist
    # them so render_email picks them up. We restore prior state after.
    existing = await get_override(db, user.id, template_key)
    transient = None
    prev = None
    if body.subject_override is not None or body.body_override is not None:
        if existing is None:
            transient = EmailTemplateOverride(
                id=uuid.uuid4(),
                user_id=user.id,
                template_key=template_key,
                subject_override=(body.subject_override or "").strip() or None,
                body_override=(body.body_override or "").strip() or None,
            )
            db.add(transient)
        else:
            prev = {
                "subject": existing.subject_override,
                "body": existing.body_override,
            }
            existing.subject_override = (body.subject_override or "").strip() or None
            existing.body_override = (body.body_override or "").strip() or None
        await db.commit()

    try:
        subject, html_body = await render_email(db, template_key, user.id, **sample)
        await service.send_email(
            smtp_config,
            to=user.email,  # Rule 12: server-controlled
            subject=f"[TEST] {subject}",
            html_body=html_body,
        )
    finally:
        if transient is not None:
            await db.delete(transient)
            await db.commit()
        elif existing is not None and prev is not None:
            existing.subject_override = prev["subject"]
            existing.body_override = prev["body"]
            await db.commit()

    return {"data": {"detail": f"Test sent to {user.email}"}}


def _sample_variables(template_key: str, product_name: str) -> dict:
    """Realistic sample values for every placeholder so the admin sees
    a rendered preview, not a wall of {token} text. Slug-aligned with
    spec/placeholders.md."""
    common = {"product_name": product_name, "year": 2026}
    if template_key == "password_reset":
        return {
            **common,
            "user_name": "Jane Smith",
            "reset_url": "https://app.example.com/auth/password-reset/confirm/sample-token",
            "expires_in": "1 hour",
            "support_email": "support@example.com",
        }
    if template_key == "admin_invite":
        return {
            **common,
            "invitee_name": "Jane Smith",
            "inviter_name": "Admin User",
            "organization_name": "Example Org",
            "invite_url": "https://app.example.com/invite/sample-token",
            "support_email": "support@example.com",
        }
    if template_key == "welcome":
        return {
            **common,
            "user_name": "Jane Smith",
            "user_email": "jane@example.com",
            "login_url": "https://app.example.com/login",
            "onboarding_url": "https://app.example.com/dashboard",
            "support_email": "support@example.com",
        }
    if template_key == "password_changed":
        return {
            **common,
            "user_name": "Jane Smith",
            "changed_at": "2026-05-25 18:32 UTC",
            "support_email": "support@example.com",
        }
    if template_key == "generic_notification":
        return {
            **common,
            "user_name": "Jane Smith",
            "event_title": "New comment on your post",
            "event_body": "Sarah from Acme Corp: 'Can we move our 3pm to Thursday?'",
            "action_url": "https://app.example.com/comments/123",
            "action_label": "View comment",
            "type_label": "comment mentions",
            "preferences_url": "https://app.example.com/settings?tab=notif-prefs",
        }
    if template_key == "test_email":
        return common
    return common
