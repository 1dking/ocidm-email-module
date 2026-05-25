"""Fernet-based symmetric encryption for secrets stored at rest.

Used for smtp_configs.encrypted_password (Rule 8). The ENCRYPTION_KEY
env var holds the key; if absent in development, a one-shot ephemeral
key is generated (with a loud warning — encrypted rows won't survive
a restart). Production deployments MUST set ENCRYPTION_KEY.

Extracted verbatim from OSM (commit 3180bb5, May 17, 2026) with one
rename: OSM uses FERNET_KEY in the env-var warning; the module uses
ENCRYPTION_KEY to align with spec/env-vars.md.
"""
from __future__ import annotations

import logging
import os

from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)

_service: "EncryptionService | None" = None


class EncryptionService:
    """Fernet-based symmetric encryption for secrets stored in the database."""

    def __init__(self, key: str) -> None:
        key_bytes = key.encode() if isinstance(key, str) else key
        self._fernet = Fernet(key_bytes)

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()


def init_encryption_service(key: str) -> EncryptionService:
    global _service
    if not key:
        if os.getenv("DATABASE_URL", "").startswith("postgresql"):
            raise RuntimeError("ENCRYPTION_KEY must be set in production")
        key = Fernet.generate_key().decode()
        logger.warning(
            "Using ephemeral encryption key (development only) — "
            "encrypted data will be lost on restart. Set ENCRYPTION_KEY "
            "for persistence."
        )
    _service = EncryptionService(key)
    return _service


def get_encryption_service() -> EncryptionService:
    if _service is None:
        raise RuntimeError(
            "Encryption service not initialized. Call init_encryption_service() first."
        )
    return _service
