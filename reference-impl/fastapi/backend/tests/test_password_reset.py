"""Password reset flow — token lifecycle + enumeration resistance.

CHANGES VS OSM SOURCE:
  - Imports updated for module layout:
      app.auth.models → app.auth.models_tokens (PasswordResetToken)
      app.auth.models → app.auth.user_stub (User)
      app.auth.utils → app.auth.utils_tokens (hash_password, verify_password,
                                              hash_token)
  - Rule 9 fix applied to fixtures: rows previously created with
    `token="literal-fixture"` now use `token_hash=hash_token("literal-fixture")`.
    The plaintext is what's submitted to the endpoint; the stored hash
    is what the DB row contains.
  - Assertions reading `t.token` updated to `t.token_hash`.
  - Confirm endpoint response shape: module returns {ok, user_id} not
    {access_token, refresh_token}. The consumer wraps confirm to mint
    tokens — assertions that expected access/refresh in the response
    are flagged TODO consumer-bound below.

# TODO: requires `client`, `db`, `admin_user`, `auth_header` fixtures
# from consumer project. See conftest.py for the expected shapes.

Live SMTP is mocked out: `_send_reset_email` is the only call site that
hits aiosmtplib, so we patch it to a no-op. We're testing the token
state machine + endpoint contract, not the email transport (covered by
the email service's own tests).
"""
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models_tokens import PasswordResetToken
from app.auth.user_stub import User
from app.auth.utils_tokens import hash_password, hash_token, verify_password


@pytest_asyncio.fixture(autouse=True)
async def _mock_send_email(monkeypatch):
    """Stub the SMTP send so tests don't try to dial out."""
    async def _noop(*_args, **_kwargs):
        return None

    monkeypatch.setattr(
        "app.auth.password_reset._send_reset_email", _noop
    )
    yield


@pytest_asyncio.fixture(autouse=True)
async def _reset_rate_limit_store():
    """Each test gets a clean rate-limit dict. The store is module-level
    state, so without this a single hot test could exhaust the budget."""
    from app.auth import password_reset

    password_reset._reset_attempts.clear()
    yield
    password_reset._reset_attempts.clear()


@pytest.mark.high
class TestRequestEndpoint:
    async def test_unknown_email_returns_200_no_token(
        self, client: AsyncClient, db: AsyncSession
    ):
        """Rule 5: unknown email yields the same 200 + generic message
        as a real hit, with NO token persisted."""
        resp = await client.post(
            "/api/auth/password-reset/request",
            json={"email": "nobody@nowhere.example.com"},
        )
        assert resp.status_code == 200
        assert "reset link has been sent" in resp.json()["data"]["message"]

        rows = await db.execute(select(PasswordResetToken))
        assert list(rows.scalars().all()) == []

    async def test_real_user_gets_hashed_token_persisted(
        self, client: AsyncClient, db: AsyncSession, admin_user: User
    ):
        """Rule 9: stored token_hash is a SHA-256 hex (64 chars), NOT
        the plaintext. The plaintext only travels in the email."""
        resp = await client.post(
            "/api/auth/password-reset/request",
            json={"email": admin_user.email},
        )
        assert resp.status_code == 200

        rows = await db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == admin_user.id
            )
        )
        tokens = list(rows.scalars().all())
        assert len(tokens) == 1
        t = tokens[0]
        # Rule 9: the column stores the hash, not the plaintext.
        assert t.token_hash and len(t.token_hash) == 64
        assert all(c in "0123456789abcdef" for c in t.token_hash), (
            "token_hash must be a hex SHA-256 digest"
        )
        assert t.used_at is None
        exp = t.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        assert exp > datetime.now(timezone.utc)


@pytest.mark.high
class TestConfirmEndpoint:
    async def test_expired_token_rejected(
        self, client: AsyncClient, db: AsyncSession, admin_user: User
    ):
        """Rule 4: expired tokens can't redeem. 1hr TTL bounds leaked
        link reuse."""
        import uuid

        plaintext = "expired-token-fixture-xyz"
        record = PasswordResetToken(
            id=uuid.uuid4(),
            user_id=admin_user.id,
            token_hash=hash_token(plaintext),  # Rule 9: store hash
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        db.add(record)
        await db.commit()

        resp = await client.post(
            "/api/auth/password-reset/confirm",
            json={"token": plaintext, "new_password": "NewPass123!"},
        )
        # The module's ValidationError surfaces here. Consumer projects
        # map it to 400; OSM's mapping uses 422. Accept either to keep
        # the test portable.
        # TODO: pin to the consumer's chosen status code in your project.
        assert resp.status_code in (400, 422)
        # Password unchanged
        await db.refresh(admin_user)
        # TODO consumer-bound: assertion requires the OSM-style admin_user
        # fixture to seed a known password. Your fixture should set
        # admin_user.hashed_password to a known value during setup.
        if admin_user.hashed_password:
            assert verify_password(
                "TestPass123!", admin_user.hashed_password
            ) or not verify_password("NewPass123!", admin_user.hashed_password)

    async def test_single_use_token(
        self, client: AsyncClient, db: AsyncSession, admin_user: User
    ):
        """Rule 4: once a token redeems a reset, replay must fail."""
        import uuid

        plaintext = "single-use-token-fixture"
        record = PasswordResetToken(
            id=uuid.uuid4(),
            user_id=admin_user.id,
            token_hash=hash_token(plaintext),  # Rule 9
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(record)
        await db.commit()

        ok = await client.post(
            "/api/auth/password-reset/confirm",
            json={"token": plaintext, "new_password": "FirstPass123!"},
        )
        assert ok.status_code == 200, ok.text
        # TODO consumer-bound: module returns {ok, user_id}; consumer wraps
        # to mint access/refresh tokens. If you've wrapped, restore:
        # body = ok.json()["data"]
        # assert body["access_token"] and body["refresh_token"]

        # Replay — must fail.
        replay = await client.post(
            "/api/auth/password-reset/confirm",
            json={"token": plaintext, "new_password": "SecondPass456!"},
        )
        assert replay.status_code in (400, 422)

        # Verify the FIRST password stuck and the SECOND never wrote.
        await db.refresh(admin_user)
        assert verify_password("FirstPass123!", admin_user.hashed_password)
        assert not verify_password("SecondPass456!", admin_user.hashed_password)

    async def test_invalidates_other_live_tokens(
        self, client: AsyncClient, db: AsyncSession, admin_user: User
    ):
        """Rule 7: redeeming any reset token invalidates all siblings."""
        import uuid

        plaintext_old = "older-token-fixture"
        plaintext_new = "newer-token-fixture"
        db.add(PasswordResetToken(
            id=uuid.uuid4(),
            user_id=admin_user.id,
            token_hash=hash_token(plaintext_old),  # Rule 9
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        db.add(PasswordResetToken(
            id=uuid.uuid4(),
            user_id=admin_user.id,
            token_hash=hash_token(plaintext_new),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        await db.commit()

        # Redeem the newer one
        resp = await client.post(
            "/api/auth/password-reset/confirm",
            json={"token": plaintext_new, "new_password": "Reset123!"},
        )
        assert resp.status_code == 200, resp.text

        # The older token must now be unusable.
        replay = await client.post(
            "/api/auth/password-reset/confirm",
            json={"token": plaintext_old, "new_password": "Other999!"},
        )
        assert replay.status_code in (400, 422)


@pytest.mark.normal
class TestRateLimit:
    async def test_rate_limit_kicks_in_after_three(
        self, client: AsyncClient, admin_user: User
    ):
        """Rule 6: 3 requests per email per hour, 4th returns 429."""
        for _ in range(3):
            ok = await client.post(
                "/api/auth/password-reset/request",
                json={"email": admin_user.email},
            )
            assert ok.status_code == 200

        capped = await client.post(
            "/api/auth/password-reset/request",
            json={"email": admin_user.email},
        )
        assert capped.status_code == 429
