"""SMTP config CRUD + send_email pipeline.

Extracted from OSM email/service.py — kept the in-scope core
(Jinja2 env, SMTP CRUD, resolve_smtp_config, send_email). Dropped
the high-level invoice / payment_reminder / payment_confirmation /
estimate workflows (OOS, stay in PORTABLE ACCOUNTING MODULE).

For the bigger picture see /spec/flows/send-pipeline.md.
"""
import uuid
from datetime import datetime, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Optional, Sequence

import aiosmtplib
from jinja2 import Environment, FileSystemLoader
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.core.encryption import get_encryption_service
from app.core.exceptions import NotFoundError, ValidationError

from .models import SmtpConfig
from .schemas import SmtpConfigCreate, SmtpConfigUpdate


# ---------------------------------------------------------------------------
# Jinja2 template environment
# ---------------------------------------------------------------------------
# The system default templates live in this package alongside the code.
# Consumer projects may replace _TEMPLATE_DIR with a path to their own
# customized template tree if they prefer file-level customization over
# the per-user EmailTemplateOverride pattern.

_TEMPLATE_DIR = Path(__file__).parent / "templates"
_jinja_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=True,
)


def render_template(template_name: str, **context: object) -> str:
    """Render a Jinja2 HTML email template with the given context."""
    template = _jinja_env.get_template(template_name)
    return template.render(**context)


# ---------------------------------------------------------------------------
# SMTP Config CRUD
# ---------------------------------------------------------------------------
# Consumer projects must wire these through their auth + RLS. The
# reference impl uses the OSM ownership pattern (created_by = user.id);
# Supabase consumers should use RLS instead of app-level filters.

async def create_smtp_config(
    db: AsyncSession,
    data: SmtpConfigCreate,
    user: User,
) -> SmtpConfig:
    encryption = get_encryption_service()
    encrypted_password = encryption.encrypt(data.password)

    # If this config should be the default, unset user's existing defaults first.
    if data.is_default:
        await db.execute(
            update(SmtpConfig)
            .where(SmtpConfig.is_default.is_(True), SmtpConfig.created_by == user.id)
            .values(is_default=False)
        )

    config = SmtpConfig(
        id=uuid.uuid4(),
        name=data.name,
        host=data.host,
        port=data.port,
        username=data.username,
        encrypted_password=encrypted_password,
        from_email=data.from_email,
        from_name=data.from_name,
        use_tls=data.use_tls,
        is_default=data.is_default,
        created_by=user.id,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    return config


async def list_smtp_configs(
    db: AsyncSession,
    user: User,
) -> Sequence[SmtpConfig]:
    result = await db.execute(
        select(SmtpConfig)
        .where(SmtpConfig.created_by == user.id)
        .order_by(SmtpConfig.created_at.desc())
    )
    return result.scalars().all()


async def get_smtp_config(
    db: AsyncSession,
    config_id: uuid.UUID,
    user: User | None = None,
) -> SmtpConfig:
    result = await db.execute(
        select(SmtpConfig).where(SmtpConfig.id == config_id)
    )
    config = result.scalar_one_or_none()
    if config is None:
        raise NotFoundError("SMTP config", str(config_id))
    if user is not None and config.created_by != user.id and not user.is_admin:
        raise NotFoundError("SMTP config", str(config_id))  # opaque to non-owners
    return config


async def update_smtp_config(
    db: AsyncSession,
    config_id: uuid.UUID,
    data: SmtpConfigUpdate,
    user: User,
) -> SmtpConfig:
    config = await get_smtp_config(db, config_id, user)
    encryption = get_encryption_service()

    update_data = data.model_dump(exclude_unset=True)

    # Handle password encryption if a new password was provided. Treat
    # both "key absent" and "key present but None/empty" as "preserve
    # existing password" — the second case is what the frontend Edit
    # form produces when the admin leaves the password field blank.
    if "password" in update_data:
        raw_password = update_data.pop("password")
        if raw_password:
            config.encrypted_password = encryption.encrypt(raw_password)

    # If setting this config as default, unset other defaults first.
    if update_data.get("is_default"):
        await db.execute(
            update(SmtpConfig)
            .where(SmtpConfig.is_default.is_(True), SmtpConfig.id != config_id)
            .values(is_default=False)
        )

    for field, value in update_data.items():
        setattr(config, field, value)

    await db.commit()
    await db.refresh(config)
    return config


async def delete_smtp_config(
    db: AsyncSession,
    config_id: uuid.UUID,
    user: User,
) -> None:
    config = await get_smtp_config(db, config_id, user)
    await db.delete(config)
    await db.commit()


async def get_default_config(db: AsyncSession) -> SmtpConfig:
    result = await db.execute(
        select(SmtpConfig).where(SmtpConfig.is_default.is_(True))
    )
    config = result.scalar_one_or_none()
    if config is None:
        raise NotFoundError("SMTP config", "default")
    return config


async def get_user_smtp_config(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> Optional[SmtpConfig]:
    """Most recent default for this user, else most recent of any."""
    result = await db.execute(
        select(SmtpConfig)
        .where(SmtpConfig.created_by == user_id)
        .order_by(SmtpConfig.is_default.desc(), SmtpConfig.created_at.desc())
    )
    return result.scalars().first()


async def resolve_smtp_config(
    db: AsyncSession,
    user: User,
    smtp_config_id: Optional[uuid.UUID] = None,
) -> SmtpConfig:
    """Resolve SMTP config: explicit ID > user's own config > system default.

    Consumer projects without a system default may want to raise here
    instead — depends on whether the deployment ships with shared SMTP
    creds via env vars or requires every user to configure their own.
    """
    if smtp_config_id:
        return await get_smtp_config(db, smtp_config_id, user)
    user_config = await get_user_smtp_config(db, user.id)
    if user_config:
        return user_config
    return await get_default_config(db)


# ---------------------------------------------------------------------------
# Email sending — the universal send pipeline
# ---------------------------------------------------------------------------

async def send_email(
    smtp_config: SmtpConfig,
    to: str,
    subject: str,
    html_body: str,
    attachments: Optional[list[tuple[str, bytes, str]]] = None,
) -> None:
    """Send an email via SMTP.

    Parameters
    ----------
    smtp_config:
        The SMTP configuration to use.
    to:
        Recipient email address.
    subject:
        Email subject line.
    html_body:
        Rendered HTML content.
    attachments:
        Optional list of ``(filename, data_bytes, mime_type)`` tuples.

    Caller is responsible for wrapping in try/except per Rule 3 — this
    function raises on SMTP errors.
    """
    encryption = get_encryption_service()
    password = encryption.decrypt(smtp_config.encrypted_password)

    # Prevent SMTP header injection by stripping CR/LF from all header values.
    def _sanitize_header(value: str) -> str:
        return value.replace("\r", "").replace("\n", " ") if value else value

    safe_subject = _sanitize_header(subject)
    safe_to = _sanitize_header(to)
    safe_from_name = _sanitize_header(smtp_config.from_name)
    safe_from_email = _sanitize_header(smtp_config.from_email)

    msg = MIMEMultipart("mixed")
    msg["From"] = f"{safe_from_name} <{safe_from_email}>"
    msg["To"] = safe_to
    msg["Subject"] = safe_subject

    msg.attach(MIMEText(html_body, "html", "utf-8"))

    if attachments:
        for filename, data_bytes, mime_type in attachments:
            maintype, subtype = (
                mime_type.split("/", 1) if "/" in mime_type
                else ("application", "octet-stream")
            )
            part = MIMEApplication(data_bytes, Name=filename)
            part["Content-Disposition"] = f'attachment; filename="{filename}"'
            msg.attach(part)

    await aiosmtplib.send(
        msg,
        hostname=smtp_config.host,
        port=smtp_config.port,
        username=smtp_config.username,
        password=password,
        start_tls=smtp_config.use_tls,
    )
