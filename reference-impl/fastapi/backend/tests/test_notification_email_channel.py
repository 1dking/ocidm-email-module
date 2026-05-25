"""Email channel of the notification dispatcher.

CHANGES VS OSM SOURCE:
  - OSM tests `app.notifications.service.create_notification` which fans
    out to in-app + email + SMS based on per-user notification_preferences.
    The module ships only the email-channel dispatcher (Pattern A) at
    `app.notifications.dispatch.dispatch_to_email`. Tests rewritten to
    target the module's surface directly.
  - notification_preferences excluded per Ambiguity G — preference checks
    are consumer-owned. Tests no longer assert pref toggling.
  - Imports updated for module layout.

Coverage:
  - dispatch_to_email fires send_email when called (Rule 3-compliant
    happy path — caller's primary op already completed)
  - dispatch_to_email NEVER raises on SMTP failure (Rule 3)
  - dispatch_to_email skips cleanly when user is missing/inactive
  - dispatch_to_email skips cleanly when no SMTP config available

# TODO: requires `db`, `admin_user`, `team_member_user` fixtures from
# consumer project.
"""
import uuid

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.config import Settings
from app.core.encryption import init_encryption_service
from app.email.models import SmtpConfig
from app.notifications.dispatch import dispatch_to_email
from tests.conftest import TEST_SETTINGS

init_encryption_service(TEST_SETTINGS.encryption_key)


@pytest_asyncio.fixture
async def smtp_config(db: AsyncSession, admin_user: User) -> SmtpConfig:
    """A minimal SMTP config owned by admin_user."""
    from app.core.encryption import get_encryption_service

    cfg = SmtpConfig(
        id=uuid.uuid4(),
        name="Test SMTP",
        host="smtp.example.com",
        port=587,
        username="noreply@example.com",
        encrypted_password=get_encryption_service().encrypt("dummy"),
        from_email="noreply@example.com",
        from_name="Test Product",
        use_tls=True,
        is_default=True,
        created_by=admin_user.id,
    )
    db.add(cfg)
    await db.commit()
    await db.refresh(cfg)
    return cfg


@pytest_asyncio.fixture
async def capture_email_sends(monkeypatch):
    """Replace email.service.send_email with an in-memory recorder."""
    sent: list[dict] = []

    async def _stub_send(smtp_config, to, subject, html_body, attachments=None):
        sent.append({
            "to": to,
            "subject": subject,
            "html_body": html_body,
        })

    monkeypatch.setattr("app.email.service.send_email", _stub_send)
    return sent


@pytest.mark.high
async def test_email_channel_fires_for_known_event(
    db: AsyncSession,
    admin_user: User,
    smtp_config: SmtpConfig,
    capture_email_sends: list[dict],
):
    """dispatch_to_email for "user.password_changed" produces an
    outbound email rendered via the password_changed template."""
    settings = Settings()
    settings.brand_product_name = "Test Product"
    settings.brand_support_email = "support@test.example.com"

    await dispatch_to_email(
        db,
        event_slug="user.password_changed",
        user_id=admin_user.id,
        ctx={"user_name": admin_user.full_name or admin_user.email},
        settings=settings,
    )

    assert len(capture_email_sends) == 1
    sent = capture_email_sends[0]
    assert sent["to"] == admin_user.email
    assert "Test Product" in sent["subject"]  # template subject has {product_name}
    assert "Test Product" in sent["html_body"]


@pytest.mark.high
async def test_email_channel_uses_default_handler_for_unknown_event(
    db: AsyncSession,
    admin_user: User,
    smtp_config: SmtpConfig,
    capture_email_sends: list[dict],
):
    """Unknown event_slug routes through the generic_notification
    handler — caller supplies event_title + event_body."""
    settings = Settings()
    settings.brand_product_name = "Test Product"

    await dispatch_to_email(
        db,
        event_slug="some.product.specific.event",
        user_id=admin_user.id,
        ctx={
            "event_title": "Custom event happened",
            "event_body": "Details here",
        },
        settings=settings,
    )

    assert len(capture_email_sends) == 1
    assert "Custom event happened" in capture_email_sends[0]["subject"]


@pytest.mark.high
async def test_smtp_failure_does_not_propagate(
    db: AsyncSession,
    admin_user: User,
    smtp_config: SmtpConfig,
    monkeypatch,
):
    """Rule 3: SMTP raising must NOT propagate out of dispatch_to_email.
    The caller's primary operation has already succeeded; email failure
    is logged + swallowed."""
    async def _boom(*args, **kwargs):
        raise RuntimeError("smtp server unreachable")

    monkeypatch.setattr("app.email.service.send_email", _boom)

    settings = Settings()

    # Must NOT raise.
    await dispatch_to_email(
        db,
        event_slug="user.password_changed",
        user_id=admin_user.id,
        ctx={"user_name": "Test"},
        settings=settings,
    )


@pytest.mark.normal
async def test_inactive_user_is_skipped(
    db: AsyncSession,
    admin_user: User,
    capture_email_sends: list[dict],
):
    """Inactive users don't receive notification emails. Same skip
    semantics as the password reset path."""
    admin_user.is_active = False
    await db.commit()

    settings = Settings()

    await dispatch_to_email(
        db,
        event_slug="user.password_changed",
        user_id=admin_user.id,
        ctx={},
        settings=settings,
    )

    assert capture_email_sends == []


@pytest.mark.normal
async def test_no_smtp_config_skips_cleanly(
    db: AsyncSession,
    admin_user: User,
    capture_email_sends: list[dict],
):
    """No user SMTP config AND no system default = quiet no-op via the
    swallowed exception path (Rule 3). NotFoundError doesn't propagate."""
    # No smtp_config fixture used — nothing in the DB.
    settings = Settings()

    await dispatch_to_email(
        db,
        event_slug="user.password_changed",
        user_id=admin_user.id,
        ctx={"user_name": "Test"},
        settings=settings,
    )

    assert capture_email_sends == []
