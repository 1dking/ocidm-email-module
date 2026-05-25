# Environment variables

Complete env var catalog the module consumes.

## SMTP

| Variable | Required | Default | Notes |
|---|---|---|---|
| `SMTP_HOST` | yes | — | e.g. `smtp.dreamhost.com` |
| `SMTP_PORT` | yes | `587` | `587` for STARTTLS, `465` for SSL |
| `SMTP_USER` | yes | — | e.g. `noreply@ocidm.io` |
| `SMTP_PASS` | yes | — | Mailbox password. **Never commit. Never log.** |
| `SMTP_USE_TLS` | no | `true` | `true` for STARTTLS port 587 |
| `SMTP_FROM_NAME` | yes | — | Friendly From: name, e.g. `"OCIDM"` |
| `SMTP_FROM_EMAIL` | yes | — | From: address. **MUST have SPF+DKIM on the domain.** |

## Encryption

| Variable | Required | Default | Notes |
|---|---|---|---|
| `ENCRYPTION_KEY` | yes | — | Base64-encoded 32-byte key. Used to encrypt `smtp_configs.encrypted_password` at rest. |

**Generate (Python — Fernet, used by FastAPI reference):**
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

**Generate (Node — AES-256-GCM, used by Next.js consumer):**
```bash
node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"
```

**Rotation:** rotating `ENCRYPTION_KEY` requires re-encrypting every `smtp_configs.encrypted_password` row with the new key. Document a migration procedure in the consumer project's ops runbook. Do not rotate without a re-encrypt migration ready.

## Password reset

| Variable | Required | Default | Notes |
|---|---|---|---|
| `PASSWORD_RESET_TOKEN_TTL_HOURS` | no | `1` | Token expiry window. Don't extend casually — longer windows widen the redemption surface. |
| `PASSWORD_RESET_RATE_LIMIT_PER_HOUR` | no | `3` | Per-email rate cap (Rule 6). |

## Application

| Variable | Required | Default | Notes |
|---|---|---|---|
| `APP_BASE_URL` | yes | — | e.g. `https://app.ocidm.io`. Used to build reset URLs, invite URLs, login URL. Must NOT include trailing slash. |

## Brand variables

See [brand-variables.md](brand-variables.md) for the full `BRAND_*` catalog.

## Notes on secret management

- `SMTP_PASS` and `ENCRYPTION_KEY` are credentials. Store in your platform's secret manager (Vercel env vars, AWS Secrets Manager, Doppler, GitHub Secrets for CI, etc.). Never commit either.
- Per Rule 8, `smtp_configs.encrypted_password` columns are encrypted with `ENCRYPTION_KEY` at rest. Per the same rule, API responses for `SmtpConfig` return a masked placeholder, not the encrypted blob and never the plaintext.
- Per the "No PII in logs" companion rule, `SMTP_PASS` must be filtered out of any structured logger that captures process environment.
