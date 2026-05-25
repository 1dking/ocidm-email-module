"""Test configuration stub.

The extracted tests assume consumer-provided fixtures that the module
reference does NOT ship. Consumer projects supply:
  - `client`: httpx.AsyncClient configured against the consumer's FastAPI app
  - `db`: AsyncSession bound to a test database
  - `admin_user`: User row with is_admin=True
  - `member_user`: non-admin User row (any non-admin role tier)
  - `readonly_user`: read-only User row (for permission-boundary tests)
  - `auth_header(user)`: helper that returns {"Authorization": "Bearer ..."}
  - `TEST_SETTINGS`: a Settings instance with a deterministic ENCRYPTION_KEY

This file provides minimal shapes so the test files import cleanly
under `pytest --collect-only`. Running the tests against a real DB
requires the consumer's full conftest.

Ambiguity J assumption: User model has at least
{id, email, full_name, is_active, is_admin, hashed_password, created_at}.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass

import pytest

from cryptography.fernet import Fernet


@dataclass
class _TestSettings:
    """Minimal Settings stub. Consumer projects replace with real config."""
    fernet_key: str = Fernet.generate_key().decode()
    encryption_key: str = ""
    secret_key: str = "test-secret-key-replace-in-consumer"
    public_base_url: str = "https://test.example.com"
    app_base_url: str = "https://test.example.com"
    brand_product_name: str = "Test Product"
    brand_support_email: str = "support@test.example.com"
    brand_domain: str = "test.example.com"

    def __post_init__(self):
        # Tests reference TEST_SETTINGS.fernet_key; map to encryption_key
        # for the module's helper.
        if not self.encryption_key:
            self.encryption_key = self.fernet_key


TEST_SETTINGS = _TestSettings()


def auth_header(user) -> dict:
    """Build an auth header for a given user.

    Consumer projects replace this with their real token-minting logic
    (JWT signed with secret_key, session cookie, etc). The stub returns
    a header that consumer middleware can interpret. Tests that exercise
    real auth must replace this.
    """
    return {"Authorization": f"Bearer test-token-for-{user.id}"}


@pytest.fixture
def stub_user_factory():
    """Stub factory — real fixtures live in consumer conftest.

    Tests reference `admin_user`, `member_user`, `readonly_user`
    directly. Consumer conftest must supply those. This factory is here
    so the test file imports don't fail under `pytest --collect-only`.
    """
    from app.auth.user_stub import User

    def _make(email: str, is_admin: bool = False) -> User:
        return User(
            id=uuid.uuid4(),
            email=email,
            full_name=email.split("@")[0],
            hashed_password=None,
            is_active=True,
            is_admin=is_admin,
        )
    return _make
