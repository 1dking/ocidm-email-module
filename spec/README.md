# /spec — stack-agnostic source of truth

This directory is the canonical specification for the OCIDM Email Module. The reference implementation at [../reference-impl/fastapi/](../reference-impl/fastapi/) exists to validate the spec against real production use; **the spec is the contract, not the reference port**.

## How to read this directory

Start with `../SECURITY.md` (12 architectural rules). Everything below is implementation of those rules.

### `schema.sql`
Postgres-flavored DDL for the 3 required tables (smtp_configs, email_template_overrides, password_reset_tokens) and 2 optional tables (email_send_log, notification_events). Each table has inline comments explaining what consumer-side FK targets are required.

### `templates/`
The 7 system default email templates (Jinja2). Override-able subject + body, but the HTML structure stays here.

Slugs:
- `base_layout` — wraps every email; brand header + footer
- `welcome` — sent on register or admin-invite acceptance
- `password_reset` — sent on forgot-password request
- `admin_invite` — sent when admin creates user with `send_invite=true`
- `password_changed` — sent after successful password reset (security audit signal)
- `generic_notification` — sent for any registered notification event with the email channel enabled
- `test_email` — sent by SMTP Settings → "Send Test Email" button

Each template has a paired `<slug>.subject.txt` with the system default subject line.

### `placeholders.md`
Per-slug catalog of `{placeholder}` variables admins may use in overrides. The renderer validates against this list — any unknown placeholder renders as literal `{whatever}` which makes the bug visible in QA.

### `flows/`
Sequence + invariants for each user-facing flow. Each file describes:
- The trigger that fires the flow
- The data path through services, models, and templates
- The rules from `SECURITY.md` that bind on this flow
- Failure modes + recovery

Files:
- `send-pipeline.md` — the base `send_email(slug, ctx, user_id)` pipeline that every flow rides on
- `password-reset.md`
- `welcome.md`
- `admin-invite.md`
- `notification-channel.md`

### `brand-variables.md`
Per-deployment brand customization variables (set via env vars or, for multi-brand SaaS, a `brand_config` table).

### `env-vars.md`
The full environment variable catalog the module needs.

### `tests/`
- `verification-gate.md` — 7-step manual gate to walk after install
- `scenarios/` — Gherkin-style scenarios that any port can implement against

## Provenance

Spec authored from OSM production source (`accountant.ocidm.io`, commits 3180bb5 + 4bd2bb3 + 0eea530, May 17, 2026). Where OSM deviates from the spec, the spec wins; the FastAPI reference port fixes the deviation. See `../CHANGELOG.md` for the list of deviations resolved during extraction.
