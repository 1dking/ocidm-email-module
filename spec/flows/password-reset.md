# Flow: password reset

Two endpoints. Single security-critical flow.

## Endpoints

```
POST /api/auth/password-reset/request    body: { email }
POST /api/auth/password-reset/confirm    body: { token, new_password }
```

The request endpoint is unauthenticated. The confirm endpoint is unauthenticated — successful confirm issues a fresh session.

## Sequence — initiate

```
POST /api/auth/password-reset/request { email: "alice@example.com" }

1. normalize email (strip + lowercase)
2. check_rate_limit(email)
   ├─ count password_reset_tokens rows for this email in last 1 hour
   │  (the count is by recipient email — joined through user lookup
   │   OR maintained in a sidecar in-memory window per process)
   └─ if count >= RATE_LIMIT (3): return 200 (no-enumeration, Rule 5)
                                  + log the rate-limit hit
                                  + do NOT send
3. lookup user by email
   └─ if user not found OR user.is_active=false:
        return 200 (no-enumeration, Rule 5)
        + log silent-no-op
4. user found:
   a. mark all existing live tokens for this user as used_at = NOW()
      (sibling-token invalidation BEFORE issuing new — see Rule 7
       applied at issue-time, not just confirm-time)
   b. generate raw_token = secrets.token_urlsafe(64)
   c. token_hash = sha256(raw_token).hexdigest()      ← Rule 9
   d. INSERT password_reset_tokens (user_id, token_hash, expires_at = NOW() + 1h)
   e. reset_url = f"{APP_BASE_URL}/auth/password-reset/confirm/{raw_token}"
   f. send_email('password_reset', {user_name, reset_url, expires_in, ...}, user_id)
      (wrap in try/except per Rule 3 — failure logged, not raised)
   g. return 200
```

⚠ **CRITICAL — OSM deviation:** OSM v1 (commit 3180bb5) stores the **plaintext token** in `password_reset_tokens.token`. The spec **mandates** the SHA-256 hash, per Rule 9. The FastAPI reference port at [../reference-impl/fastapi/](../../reference-impl/fastapi/) fixes this during extraction. Consumers porting from OSM source code directly (not via this spec) **MUST patch** this gap during their port — see "Migration: OSM → spec" below.

## Sequence — confirm

```
POST /api/auth/password-reset/confirm { token: "raw...", new_password: "..." }

1. token_hash = sha256(token).hexdigest()
2. SELECT * FROM password_reset_tokens WHERE token_hash = $1
   └─ if not found: 400 "Invalid or expired reset link" (generic message)
3. if record.used_at is not NULL: 400 (same generic message)
4. if record.expires_at < NOW(): 400 (same generic message)
5. SELECT user where id = record.user_id
   └─ if not found OR not is_active: 400 (same generic message)
6. ATOMIC transaction:
   a. UPDATE users SET hashed_password = hash(new_password) WHERE id = ?
   b. UPDATE password_reset_tokens SET used_at = NOW()
      WHERE id = record.id    ← this token marked used
   c. UPDATE password_reset_tokens SET used_at = NOW()
      WHERE user_id = ? AND id != record.id AND used_at IS NULL
                              ← sibling tokens (Rule 7)
   d. UPDATE refresh_tokens SET revoked = TRUE
      WHERE user_id = ? AND revoked = FALSE
                              ← refresh tokens (Rule 7)
   e. issue fresh access + refresh tokens
7. send_email('password_changed', {user_name, changed_at, ...}, user_id)
   (wrap in try/except — failure logged, not raised. Rule 3.)
8. return 200 { access_token, refresh_token } for auto-login
```

## Bound rules

- **Rule 4: single-use tokens.** Atomic check-and-set on `used_at` during confirm.
- **Rule 5: no-enumeration.** Initiate always returns 200 regardless of whether the email exists.
- **Rule 6: rate limit by email.** 3 per email per hour.
- **Rule 7: sibling + refresh invalidation.** Confirm cascades the password change to all other live tokens AND active sessions.
- **Rule 9: token hashes only.** Database never sees the plaintext token; only the SHA-256 hash.
- **Companion: no PII in logs.** The email address may appear in log lines for rate-limit and "user not found" events (it's the rate-limit key, unavoidable). The token (raw OR hashed) MUST NOT appear in logs.

## Timing-safe concern (carried forward from OSM)

OSM `password_reset.py:96-99` notes: the unknown-email branch returns immediately, while the user-found branch does DB writes + SMTP send. A patient attacker can distinguish responses by latency, partially defeating Rule 5.

**v0.1.0 mitigation:** rate limit hides the timing signal at the population level — an attacker can probe 3 emails per hour per IP they control.

**v1.0 hardening (deferred):** equalize the request path. Easiest approach: always issue the token + always attempt SMTP send (to a `/dev/null` mailbox for unknown emails — wasteful but timing-flat). Document in consumer ops runbook.

## Migration: OSM → spec

For consumers porting from OSM source rather than from this spec:

1. Run a migration adding `token_hash` column to `password_reset_tokens`.
2. **Invalidate all existing tokens** during the migration (`UPDATE password_reset_tokens SET used_at = NOW() WHERE used_at IS NULL`). Don't try to backfill `token_hash` from the plaintext — the plaintext shouldn't have existed in the DB in the first place, and orphaning all live tokens is the correct response.
3. Drop the `token` column once application code is fully updated.
4. Application code: hash on insert, hash on confirm lookup.
5. The migration window is a brief blackout (anyone with a live reset link must request a new one). Communicate via banner / status page.
