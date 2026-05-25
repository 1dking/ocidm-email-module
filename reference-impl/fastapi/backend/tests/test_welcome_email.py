"""Welcome email — fires on registration + admin-invite, never blocks
account creation when SMTP misbehaves (Rule 10).

CHANGES VS OSM SOURCE:
  - Imports updated for module layout.
  - send_welcome_email is consumer-bound — OSM had `app.auth.service.send_welcome_email`;
    module reference doesn't ship a register endpoint or auto-welcome on
    invite-accept (per spec/flows/welcome.md, that's the consumer wiring).
    Tests retain the patch-the-helper pattern but with a # TODO marker
    showing where the consumer's helper lives.

# TODO: requires `client`, `db`, `admin_user`, `auth_header` fixtures
# from consumer project. Also requires consumer's register endpoint
# at /api/auth/register and consumer-implemented send_welcome_email
# helper. The module reference does NOT ship these — they're
# consumer-owned per spec/flows/welcome.md.
"""
import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.core.encryption import init_encryption_service
from app.email.models import SmtpConfig
from tests.conftest import TEST_SETTINGS, auth_header

init_encryption_service(TEST_SETTINGS.encryption_key)


@pytest.mark.high
async def test_welcome_email_sent_on_register(
    client: AsyncClient,
    db: AsyncSession,
    monkeypatch,
):
    """First-time registration must dispatch a welcome email after the
    user row commits (Rule 10).

    # TODO consumer-bound: the register endpoint at /api/auth/register
    # is consumer-owned. The send-welcome helper is also consumer-owned.
    # Patch the path the consumer wires up.
    """
    sent_calls: list[dict] = []

    async def _capture(_db, user, _settings):
        sent_calls.append({"email": user.email, "name": user.full_name})

    # TODO: patch consumer's send_welcome_email helper path.
    monkeypatch.setattr("app.auth.service.send_welcome_email", _capture)

    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "founder@example.com",
            "password": "FirstUser123!",
            "full_name": "First User",
        },
    )
    assert resp.status_code == 201, resp.text
    assert len(sent_calls) == 1
    assert sent_calls[0]["email"] == "founder@example.com"
    assert sent_calls[0]["name"] == "First User"


@pytest.mark.high
async def test_welcome_email_sent_on_admin_invite_acceptance(
    client: AsyncClient,
    db: AsyncSession,
    admin_user: User,
    monkeypatch,
):
    """When admin creates a user with send_invite=true AND the new user
    accepts the invite, the welcome email fires (Tier 3 in OSM).

    The module's admin-invite endpoint at router_admin_invite.py sends
    the admin_invite email but does NOT auto-fire welcome (that lives in
    the consumer's invite-acceptance handler per spec/flows/welcome.md).

    # TODO consumer-bound: the welcome-on-acceptance wiring is consumer
    # code. This test exercises the contract: after invite acceptance,
    # ONE welcome email fires to the new user's address. Implement the
    # acceptance handler in your project and uncomment.
    """
    from app.core.encryption import get_encryption_service

    db.add(SmtpConfig(
        id=uuid.uuid4(),
        name="Default",
        host="smtp.example.com",
        port=587,
        username="noreply@example.com",
        encrypted_password=get_encryption_service().encrypt("dummy"),
        from_email="noreply@example.com",
        from_name="Test Product",
        use_tls=True,
        is_default=True,
        created_by=admin_user.id,
    ))
    await db.commit()

    sends: list[dict] = []

    async def _stub_send(smtp_config, to, subject, html_body, attachments=None):
        sends.append({"to": to, "subject": subject})

    monkeypatch.setattr("app.email.service.send_email", _stub_send)

    # Module's admin-invite endpoint fires ONE email (the admin_invite).
    # If consumer wires welcome-on-acceptance, that fires LATER from the
    # consumer's /invite/complete handler — not exercised here.
    resp = await client.post(
        "/api/auth/admin/users",
        json={
            "email": "newhire@example.com",
            "full_name": "New Hire",
            "send_invite": True,
        },
        headers=auth_header(admin_user),
    )
    assert resp.status_code == 201, resp.text

    # Just the admin_invite email from the module's endpoint.
    invite_sends = [s for s in sends if "invite" in s["subject"].lower()]
    assert len(invite_sends) == 1, f"Expected 1 invite email, got: {sends}"
    assert invite_sends[0]["to"] == "newhire@example.com"
    # TODO: when consumer wires welcome-on-acceptance, add:
    # welcome_sends = [s for s in sends if "welcome" in s["subject"].lower()]
    # assert len(welcome_sends) == 1
    # assert welcome_sends[0]["to"] == "newhire@example.com"


@pytest.mark.high
async def test_account_creation_succeeds_when_welcome_email_fails(
    client: AsyncClient,
    db: AsyncSession,
    monkeypatch,
):
    """Rule 10: SMTP blowing up during welcome must NEVER fail
    registration. The user row must persist.

    # TODO consumer-bound: requires the consumer's register endpoint.
    """
    async def _boom(*args, **kwargs):
        raise RuntimeError("smtp connection refused")

    monkeypatch.setattr("app.auth.service.send_welcome_email", _boom)

    resp = await client.post(
        "/api/auth/register",
        json={
            "email": "founder2@example.com",
            "password": "FirstUser123!",
            "full_name": "Resilient Founder",
        },
    )
    assert resp.status_code == 201, resp.text

    rows = await db.execute(
        select(User).where(User.email == "founder2@example.com")
    )
    assert rows.scalar_one_or_none() is not None
