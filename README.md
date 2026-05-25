# OCIDM Email Module

Reusable user-lifecycle email system for OCIDM products. Extracted from OSM (Accountant), the original production source.

## What this is

A spec-first module covering:

1. SMTP configuration system (per-user CRUD + test send)
2. Password reset flow (secure tokens, no-enumeration, sibling-token + refresh-token invalidation on confirm, auto-login)
3. Welcome email (on register + admin-invite acceptance)
4. Admin invite flow (with invite_link fallback)
5. Notification email channel (extensible event registration)
6. Two-tier template system (system Jinja2 defaults + admin `{placeholder}` overrides)
7. Admin Email Templates UI (customize, send test, reset to default)
8. Admin SMTP Settings UI (create config, test, save)

## What this is NOT

Out of scope (stays in the originating product or sibling modules):

- Invoice / estimate / payment-confirmation / payment-reminder emails → **PORTABLE ACCOUNTING MODULE**
- Booking / ICS emails → **OCIDM Connect Framework Module 3**
- Email absorption (Gmail-ingest of inbound mail into a memory layer) → product-specific
- In-app notifications (notification inbox, push subscriptions) → product-specific

## Repo structure

```
spec/                  — stack-agnostic source of truth (schema, templates, flows, brand vars)
reference-impl/
  fastapi/             — OSM extraction (FastAPI + SQLAlchemy + Jinja2 + React/Vite)
  nextjs/              — (planned: contributed back from the first Next.js consumer)
examples/              — preview scripts, sample integrations
SECURITY.md            — 12 architectural rules (non-negotiable)
INSTALL.md             — port + verification checklist
```

The **spec/** directory is the durable artifact. Reference implementations exist to validate the spec against real ports.

## When to use this

You are building a SaaS product that needs the user-lifecycle email surface (signup, password reset, admin invites, system notifications) and you want:

- A secure password reset flow that already accounts for sibling-token + refresh-token invalidation
- Admin-customizable email templates without granting Jinja2 access to non-engineers
- A consistent OCIDM-branded baseline that's easy to white-label per product

If you only need transactional emails for a single flow (e.g. a payment receipt), a hosted ESP API call is simpler.

## Install

See [INSTALL.md](INSTALL.md) for the full port + verification checklist.

## Architectural rules

See [SECURITY.md](SECURITY.md) for the 12 non-negotiable rules that any port must obey. These are not guidelines — violating them creates security gaps.

## Provenance

Extracted from OSM (`accountant.ocidm.io`) production source, May 17, 2026, commits 3180bb5 + 4bd2bb3 + 0eea530.

## License

MIT — see [LICENSE](LICENSE).
