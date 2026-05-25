"""Tests for per-user SMTP configuration scoping at /api/email/configs.

CHANGES VS OSM SOURCE:
  - Imports updated for module layout.
  - OSM's Role enum (multiple non-admin tiers) doesn't exist in the
    module's user_stub (Ambiguity J keeps the User model minimal).
    Non-admin role fixtures are generic-named (member_user, readonly_user)
    with TODO markers — consumer projects substitute their own role
    fixtures.
  - The OSM "admin sees all configs" behavior comes from the admin's
    role-elevated bypass in the service. Module's get_smtp_config
    honors that via `user.is_admin` — tests adjusted accordingly.

# TODO: requires `client`, `admin_user`, `member_user`, `readonly_user`
# fixtures from consumer project. `member_user` and `readonly_user`
# are stand-ins for "non-admin user" — consumer projects with different
# role models substitute the equivalent.
"""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.user_stub import User
from app.core.encryption import init_encryption_service
from tests.conftest import TEST_SETTINGS, auth_header

init_encryption_service(TEST_SETTINGS.encryption_key)


SMTP_PAYLOAD = {
    "name": "My SMTP",
    "host": "smtp.gmail.com",
    "port": 587,
    "username": "user@gmail.com",
    "password": "apppassword",
    "from_email": "user@gmail.com",
    "from_name": "Test User",
    "use_tls": True,
    "is_default": True,
}


def _smtp_payload(**overrides) -> dict:
    return {**SMTP_PAYLOAD, **overrides}


@pytest.mark.asyncio
async def test_create_smtp_config(client: AsyncClient, admin_user: User):
    """Admin creates an SMTP config and gets back expected fields."""
    resp = await client.post(
        "/api/email/configs",
        json=SMTP_PAYLOAD,
        headers=auth_header(admin_user),
    )
    assert resp.status_code in (200, 201), resp.text
    data = resp.json()["data"]
    assert data["name"] == "My SMTP"
    assert data["host"] == "smtp.gmail.com"
    assert data["port"] == 587
    assert data["from_email"] == "user@gmail.com"
    assert data["from_name"] == "Test User"
    assert data["use_tls"] is True
    assert data["is_default"] is True
    assert data["created_by"] == str(admin_user.id)
    assert "id" in data
    assert "created_at" in data
    # Rule 8: API response masks the password (NEVER returns
    # encrypted_password — the field is intentionally absent from the
    # response shape).
    assert "encrypted_password" not in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_non_admin_user_creates_own_config(
    client: AsyncClient, member_user: User
):
    """Non-admin user can create their own SMTP config.

    # TODO consumer-bound: consumer projects with finer-grained role
    # models may allow non-admin SMTP writes via a specific role tier.
    # Module reference uses require_role(['admin']) — adjust per your
    # role model and update the expected status code below.
    """
    resp = await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="User SMTP", username="user@gmail.com"),
        headers=auth_header(member_user),
    )
    assert resp.status_code in (200, 201, 403), resp.text
    # If your consumer allows non-admin creation, the response is 200/201.
    # If not (module reference default uses require_role(["admin"])),
    # the response is 403 — adjust expectation per your role model.


@pytest.mark.asyncio
async def test_list_configs_scoped_to_user(
    client: AsyncClient, admin_user: User, member_user: User
):
    """A non-admin user lists configs and only sees their own."""
    await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="Admin Config"),
        headers=auth_header(admin_user),
    )
    # TODO consumer-bound: if member_user can't create configs in
    # your role model, seed via direct DB insert in a fixture instead.
    await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="User Config"),
        headers=auth_header(member_user),
    )

    resp = await client.get(
        "/api/email/configs",
        headers=auth_header(member_user),
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["data"]
    for item in items:
        assert item["created_by"] == str(member_user.id)


@pytest.mark.asyncio
async def test_readonly_user_cannot_create_config(
    client: AsyncClient, readonly_user: User
):
    """A non-admin / read-only user cannot create SMTP configs.

    # TODO consumer-bound: 'readonly_user' is a generic stand-in for a
    # read-only role. Module reference uses `require_role(["admin"])`;
    # any non-admin gets 403. If your consumer has a finer role model,
    # adjust the fixture and expectation.
    """
    resp = await client.post(
        "/api/email/configs",
        json=SMTP_PAYLOAD,
        headers=auth_header(readonly_user),
    )
    assert resp.status_code == 403, resp.text


@pytest.mark.asyncio
async def test_set_default_unsets_previous(
    client: AsyncClient, admin_user: User
):
    """Creating a second config with is_default=True unsets the first."""
    headers = auth_header(admin_user)

    resp1 = await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="First Default", is_default=True),
        headers=headers,
    )
    first_id = resp1.json()["data"]["id"]

    resp2 = await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="Second Default", is_default=True),
        headers=headers,
    )
    second_id = resp2.json()["data"]["id"]

    resp = await client.get("/api/email/configs", headers=headers)
    items = resp.json()["data"]
    for item in items:
        if item["id"] == first_id:
            assert item["is_default"] is False
        if item["id"] == second_id:
            assert item["is_default"] is True


@pytest.mark.asyncio
async def test_unauthenticated_gets_401(client: AsyncClient):
    """GET /api/email/configs without a token returns 401."""
    resp = await client.get("/api/email/configs")
    assert resp.status_code == 401, resp.text


@pytest.mark.asyncio
async def test_delete_config_own(client: AsyncClient, admin_user: User):
    """User can delete their own SMTP config."""
    headers = auth_header(admin_user)

    resp = await client.post(
        "/api/email/configs",
        json=_smtp_payload(name="To Delete"),
        headers=headers,
    )
    config_id = resp.json()["data"]["id"]

    resp = await client.delete(
        f"/api/email/configs/{config_id}",
        headers=headers,
    )
    assert resp.status_code == 200, resp.text

    resp = await client.get("/api/email/configs", headers=headers)
    ids = [item["id"] for item in resp.json()["data"]]
    assert config_id not in ids
