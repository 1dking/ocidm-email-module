# INSTALL.md — Install + Port Checklist

Generic installation guide. For stack-specific implementation, see the reference port at [reference-impl/fastapi/](reference-impl/fastapi/) or contribute a new port at `reference-impl/<stack>/`.

## Prerequisites

- A SaaS application with an existing **users** table (or equivalent). The module assumes columns: `id` (UUID), `email` (text), `full_name` (text, nullable), `created_at` (timestamp), `is_active` (bool), `is_admin` (bool). Anything else is fine.
- An **authentication system** of your choice. The module handles password reset orchestration and admin invites — it does not handle login, session management, or registration. (Note: the FastAPI reference includes a register endpoint as a convenience, but consumer projects may already have one.)
- **PostgreSQL** (recommended) or **SQLite** (dev/small-scale). Schema in [spec/schema.sql](spec/schema.sql) targets Postgres.
- **SMTP credentials** — Dreamhost (default for OCIDM), Resend, Postmark, SendGrid, or any SMTP relay.
- **SPF + DKIM** configured for the `SMTP_FROM_EMAIL` domain. For `ocidm.io` subdomains, this is already in place via DH MailChannels. For new domains, configure before sending.

## Steps

### 1. Read the spec

- Read [SECURITY.md](SECURITY.md) end-to-end. The 12 rules are binding for any port.
- Read [spec/flows/](spec/flows/) for each flow you intend to install (password reset, welcome, admin invite, notification channel).
- Read [spec/brand-variables.md](spec/brand-variables.md) and [spec/env-vars.md](spec/env-vars.md).

### 2. Apply schema

Run [spec/schema.sql](spec/schema.sql) against your database, or write equivalent migrations for your migration tool.

3 required tables ship in v0.1.0:
- `smtp_configs` — per-user SMTP credentials (encrypted)
- `email_template_overrides` — per-user template overrides
- `password_reset_tokens` — single-use, time-bound reset tokens

2 optional tables (commented in schema.sql, see [spec/flows/](spec/flows/) for guidance on whether you need them):
- `email_send_log` — DB-backed send audit trail (v0.1.0 ships with structured app logging only; promote to table at v1.1 or per consumer choice)
- `notification_events` — event-slug → template-slug registry (alternative to per-event code handlers)

### 3. Set environment variables

See [spec/env-vars.md](spec/env-vars.md) for the full catalog. Minimum:

```
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASS=
SMTP_FROM_EMAIL=
SMTP_FROM_NAME=
ENCRYPTION_KEY=          # 32 bytes, base64 — see below for generation
APP_BASE_URL=
PASSWORD_RESET_TOKEN_TTL_HOURS=1
PASSWORD_RESET_RATE_LIMIT_PER_HOUR=3
BRAND_PRODUCT_NAME=
BRAND_LOGO_URL=
BRAND_PRIMARY_COLOR=
BRAND_ACCENT_COLOR=
BRAND_DOMAIN=
BRAND_SUPPORT_EMAIL=
BRAND_FOOTER_ADDRESS=
BRAND_UNSUBSCRIBE_URL_BASE=
```

**Generate `ENCRYPTION_KEY`:**

Python (Fernet — used by FastAPI reference):
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Node (AES-256-GCM — used by Next.js consumer):
```bash
node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"
```

### 4. Implement the send pipeline

Per [spec/flows/send-pipeline.md](spec/flows/send-pipeline.md):

```
send_email(template_slug, ctx, user_id):
  smtp = resolve_smtp_config(user_id)              # per-user override OR env default
  rendered = render_email(template_slug, ctx, user_id)  # Jinja2 default + {placeholder} override
  try:
    smtp_send(smtp, rendered, to=ctx.recipient)
    log_send(success, ...)
  except SmtpError as e:
    log_send(failure, error=e, ...)
    # DO NOT raise — rule 3
```

### 5. Wire the templates

Copy [spec/templates/](spec/templates/) into your application as the system default template set. Use Jinja2 (or your stack's equivalent) to render them with `BRAND_*` + per-flow context.

### 6. Implement the flows

For each flow your product uses:
- **Password reset** — implement per [spec/flows/password-reset.md](spec/flows/password-reset.md). Rules 4, 5, 6, 7, 9 all live here.
- **Welcome** — fire on register and admin-invite-acceptance. Rule 10.
- **Admin invite** — implement per [spec/flows/admin-invite.md](spec/flows/admin-invite.md). Rule 11.
- **Notification channel** — implement per [spec/flows/notification-channel.md](spec/flows/notification-channel.md).

### 7. Build admin UI

Two admin surfaces:
- **SMTP Settings** — per-user CRUD + "Send Test Email" (Rule 12). Reference: [reference-impl/fastapi/frontend/src/components/SmtpSettings.tsx](reference-impl/fastapi/frontend/src/components/SmtpSettings.tsx).
- **Email Templates** — list slugs + per-slug editor + send-test + reset-to-default + reveal-system-default. Reference: [reference-impl/fastapi/frontend/src/components/EmailTemplatesSettings.tsx](reference-impl/fastapi/frontend/src/components/EmailTemplatesSettings.tsx).

### 8. White-label

Set all `BRAND_*` env vars to product brand. Upload logo to `BRAND_LOGO_URL`. Tune colors. Update `BRAND_PRODUCT_NAME` everywhere.

### 9. Verify

Run the [spec/tests/verification-gate.md](spec/tests/verification-gate.md) 7-step gate end-to-end on a staging deployment before going live.

### 10. Optional: contribute your port back

If your port introduces a new stack (Next.js, Rails, Go, etc.), contribute it to `reference-impl/<stack>/` so the next product using that stack benefits.

## Deployment notes

- **ocidm.io subdomains**: SPF + DKIM already configured. Use `noreply@ocidm.io` mailbox via Dreamhost SMTP.
- **New domains**: configure SPF + DKIM **before** sending. Without these, emails land in spam.
- **High volume (>1000/day)**: use Postmark or Resend instead of shared mailbox SMTP.
- **Compliance (CASL / CAN-SPAM)**: `BRAND_FOOTER_ADDRESS` is required. `BRAND_UNSUBSCRIBE_URL_BASE` is required for non-transactional emails.

## Deferred (NOT in v0.1.0)

These features were noted in the original OSM build and are deferred:

- Email verification on signup (verify-before-activate flow)
- Account-change audit emails (settings changed, role changed)
- Login-from-new-device alerts
- Email open/click tracking pixels
- Bounce + complaint webhook handling
- CASL/CAN-SPAM centralized unsubscribes table
- Multi-step email sequences
- Per-tier email segmentation
