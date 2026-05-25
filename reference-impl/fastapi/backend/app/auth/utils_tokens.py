"""Password + token hashing helpers.

Extracted from OSM auth/utils.py — only the hashing primitives. JWT
issuance (create_access_token, create_refresh_token, decode_token)
stays in consumer auth code; the module reference invokes them via
the Settings-injected interface.
"""
import hashlib

import bcrypt


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def hash_token(token: str) -> str:
    """SHA-256 hex digest of a token.

    Used for storage of password reset tokens (Rule 9) and refresh
    tokens. Compare hashes — never store or compare plaintext.
    """
    return hashlib.sha256(token.encode()).hexdigest()
