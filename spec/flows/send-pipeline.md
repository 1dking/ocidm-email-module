# Flow: send pipeline

The base pipeline every flow rides on. Every outbound email goes through `send_email(slug, ctx, user_id)` — there is no other send path.

## Signature

```
send_email(
    template_slug: str,
    ctx: dict,
    user_id: UUID | None,
) -> SendResult
```

- `template_slug` — one of the slugs in [spec/placeholders.md](../placeholders.md).
- `ctx` — context dict supplying values for the placeholders this template uses. Plus `recipient: str` (the To: address).
- `user_id` — used to (a) resolve the user's SMTP config and template override, (b) attribute the send in logs. May be `None` for system-wide events without a per-user identity.

`SendResult` is a small struct:
- `status: 'sent' | 'failed'`
- `error_message: str | None`
- `smtp_config_id: UUID | None`

## Sequence

```
1. resolve_smtp_config(user_id)
   → per-user smtp_configs row WHERE is_default = TRUE
   → falls back to system-default env vars if none

2. render_email(template_slug, user_id, ctx)
   ├─ load system default Jinja2 template from spec/templates/<slug>.html
   ├─ render with ctx + brand vars + base_layout    → html_default
   ├─ load override (if any) from email_template_overrides WHERE
   │  user_id = ? AND template_key = ?
   ├─ if override exists:
   │  ├─ validate every {placeholder} in override.body_override is in
   │  │  spec/placeholders.md catalog for this slug
   │  ├─ html.escape() each ctx value
   │  ├─ string-substitute into override.body_override          → html_body
   │  └─ resolve subject = override.subject_override or system default
   └─ else:
      ├─ html_body = html_default
      └─ subject = system default

3. smtp_send(smtp_config, recipient, subject, html_body)
   ├─ wrap in try/except
   ├─ on success → log_send(status='sent', ...)
   └─ on failure → log_send(status='failed', error_message=str(exc), ...)
                  → return SendResult(status='failed', error_message=...)
                  → DO NOT raise (Rule 3 — never block primary operation)
```

## Logging path — v0.1.0 vs v1.1

**v0.1.0 (this release):** structured app-level logging. Every send emits a log line:

```
email.send template=password_reset user_id=<uuid> recipient=<email> status=sent smtp_config_id=<uuid>
email.send template=welcome user_id=<uuid> recipient=<email> status=failed error="SMTPAuthenticationError: ..." smtp_config_id=<uuid>
```

This is sufficient for forensic reconstruction and incident response. Cheap. No schema. Easy to ship.

**v1.1 (future):** promote to `email_send_log` table per the optional schema in [spec/schema.sql](../schema.sql). Enables queryable audit reads ("show me all sends to user X in the last 7 days"). Add via standard table-creation migration; backfill not required (forward-only).

Consumers who need the table-backed log from day one: uncomment the table in `schema.sql`, write the row alongside the log line. Same pattern, just dual-write.

## Companion behaviors

- **Per-user SMTP config selection:** if the user has multiple `smtp_configs` rows, the one with `is_default = TRUE` wins. If no per-user config exists, the system falls back to `SMTP_*` env vars.
- **Template override validation:** the renderer rejects overrides containing placeholders not in [spec/placeholders.md](../placeholders.md) for that slug. The admin UI (per [reference-impl/fastapi/frontend/src/components/EmailTemplatesSettings.tsx](../../reference-impl/fastapi/frontend/src/components/EmailTemplatesSettings.tsx)) provides a clickable-chip picker so admins discover legal placeholders by name.
- **HTML escape:** every substituted value passes through `html.escape()` before substitution into an override body. Defense-in-depth even for fields that "should be safe" (user_name, etc.).
- **No Jinja2 on overrides:** the override body is plain string substitution. Never `Template(override).render(...)`. This is Rule 1.

## Bound rules

- Rule 1: `{placeholder}` syntax for overrides only
- Rule 2: HTML-escape on every substitution
- Rule 3: failures never propagate to primary operations
- Rule 8: SMTP credentials encrypted at rest, masked in API responses
- Companion: no PII in logs (recipient_email is OK; passwords / tokens are NOT)
