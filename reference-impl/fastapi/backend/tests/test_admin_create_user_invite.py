"""POST /api/auth/admin/users — invite email path (Rule 11).

CHANGES VS OSM SOURCE:
  - Endpoint path changed: OSM `/api/auth/users` → module `/api/auth/admin/users`
    (Ambiguity K router split — admin-invite endpoint lives in
    router_admin_invite.py).
  - OSM auto-fires a welcome email alongside the invite (Tier 3 wiring).
    Module's reference does NOT auto-fire welcome — that's consumer code
    per spec/flows/welcome.md. Tests no longer assert two sends.
  - Imports updated for module layout.

Coverage:
  - send_invite=true triggers invite email + invite_link in response (Rule 11)
  - send_invite=false skips email + STILL returns invite_link (Rule 11 — always)
  - SMTP failure does NOT block user creation (Rule 3 + Rule 11)

# TODO: requires `client`, `admin_user`, `auth_header` fixtures from
# consumer project.
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.auth.user_stub import User
from app.core.encryption import init_encryption_service
from tests.conftest import TEST_SETTINGS, auth_header

init_encryption_service(TEST_SETTINGS.encryption_key)


@pytest_asyncio.fixture
async def smtp_default(db, admin_user):
    """Default SMTP owned by admin so resolve_smtp_config succeeds."""
    import uuid
    from app.core.encryption import get_encryption_service
    from app.email.models import SmtpConfig

    cfg = SmtpConfig(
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
    )
    db.add(cfg)
    await db.commit()
    return cfg


@pytest.mark.high
async def test_send_invite_true_triggers_email(
    client: AsyncClient,
    admin_user: User,
    smtp_default,
    monkeypatch,
):
    """send_invite=true must render admin_invite + dispatch via SMTP.
    Response must also carry invite_link (Rule 11 — always present)."""
    sends: list[dict] = []

    async def _stub_send(smtp_config, to, subject, html_body, attachments=None):
        sends.append({
            "to": to,
            "subject": subject,
            "html_body": html_body,
        })

    monkeypatch.setattr("app.email.service.send_email", _stub_send)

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
    body = resp.json()["data"]
    assert body["email"] == "newhire@example.com"
    # Rule 11: invite_link ALWAYS present.
    assert body.get("invite_link"), "Response must include invite_link fallback"
    assert "/invite/" in body["invite_link"]
    assert body["email_send_attempted"] is True
    assert body["email_sent"] is True

    invite_sends = [s for s in sends if "invite" in s["subject"].lower()]
    assert len(invite_sends) == 1
    sent = invite_sends[0]
    assert sent["to"] == "newhire@example.com"
    assert "New Hire" in sent["html_body"]


@pytest.mark.normal
async def test_send_invite_false_skips_email_but_includes_link(
    client: AsyncClient,
    admin_user: User,
    smtp_default,
    monkeypatch,
):
    """send_invite=false: no email fires, but invite_link STILL appears
    in the response (Rule 11 — always present, manual share path)."""
    sends: list[dict] = []

    async def _stub_send(smtp_config, to, subject, html_body, attachments=None):
        sends.append(subject)

    monkeypatch.setattr("app.email.service.send_email", _stub_send)

    resp = await client.post(
        "/api/auth/admin/users",
        json={
            "email": "newhire2@example.com",
            "full_name": "Manual Share",
            "send_invite": False,
        },
        headers=auth_header(admin_user),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()["data"]
    # No email fired.
    assert sends == []
    assert body["email_send_attempted"] is False
    # Rule 11: invite_link still present for the manual-share workflow.
    assert body.get("invite_link"), "Rule 11 — invite_link always present"


@pytest.mark.normal
async def test_invite_smtp_failure_does_not_block_create(
    client: AsyncClient,
    admin_user: User,
    smtp_default,
    monkeypatch,
):
    """Rule 3 + Rule 11: if SMTP raises, the user is still created and
    invite_link is still in the response for manual fallback."""
    async def _boom(*args, **kwargs):
        raise RuntimeError("smtp unavailable")

    monkeypatch.setattr("app.email.service.send_email", _boom)

    resp = await client.post(
        "/api/auth/admin/users",
        json={
            "email": "newhire3@example.com",
            "full_name": "Third Hire",
            "send_invite": True,
        },
        headers=auth_header(admin_user),
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()["data"]
    assert body["invite_link"], "Rule 11"
    assert body["email_send_attempted"] is True
    assert body["email_sent"] is False  # Rule 3 — failure logged, not raised
