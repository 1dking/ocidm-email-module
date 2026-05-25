# Brand variables

Per-deployment brand customization. Every email template renders against these variables; set them in env vars at deploy time (or, for multi-brand SaaS, source from a `brand_config` table the consumer maintains).

System default templates ship with OCIDM-brand defaults applied. Override per-deployment for white-label.

## Variable catalog

| Variable | Type | Default | Use |
|---|---|---|---|
| `BRAND_PRODUCT_NAME` | string | `"OCIDM"` | Header, subject lines, body copy. Example: `"ClairSight"`, `"OSM"`, `"Authority Architecture"` |
| `BRAND_PRODUCT_TAGLINE` | string | (none) | Optional subtitle. Example: `"AI Business OS"` |
| `BRAND_LOGO_URL` | URL | (none) | Logo PNG/SVG shown in header. Recommended size: 240×60px. Hosted at a public URL the recipient's mail client can fetch. |
| `BRAND_PRIMARY_COLOR` | hex | `#1A1A2E` | Header background |
| `BRAND_ACCENT_COLOR` | hex | `#E94560` | Buttons, links |
| `BRAND_TEXT_COLOR` | hex | `#0F172A` | Body text |
| `BRAND_BG_COLOR` | hex | `#FFFFFF` | Page / wrapper background |
| `BRAND_BUTTON_BG` | hex | (= `BRAND_ACCENT_COLOR`) | Button fill (override only if accent color is bad for buttons) |
| `BRAND_BUTTON_TEXT` | hex | `#FFFFFF` | Button text |
| `BRAND_DOMAIN` | hostname | `ocidm.io` | Used in support links, sender domain references |
| `BRAND_SUPPORT_EMAIL` | email | `support@ocidm.io` | "Contact support" mailto links, footer |
| `BRAND_FOOTER_ADDRESS` | string | (none) | Physical mailing address — **REQUIRED for CASL / CAN-SPAM compliance** on non-transactional emails |
| `BRAND_UNSUBSCRIBE_URL_BASE` | URL | (none) | Base URL for unsubscribe handler. Required for non-transactional emails. |
| `BRAND_SOCIAL_LINKS` | JSON | (none) | Optional. `{"linkedin": "...", "twitter": "...", "instagram": "..."}` |

## White-label checklist

When deploying the module under a new product brand:

- [ ] All `BRAND_*` env vars set
- [ ] Logo uploaded to a public URL, served via HTTPS, ≤100 KB, dimensions 240×60px recommended
- [ ] Primary + accent colors tuned to product brand (check contrast — accent on white must pass WCAG AA for buttons)
- [ ] `BRAND_PRODUCT_NAME` set; double-check it appears correctly in every template by walking `examples/preview.mjs`
- [ ] `BRAND_DOMAIN` and `BRAND_SUPPORT_EMAIL` set to product domain
- [ ] SPF + DKIM configured for `SMTP_FROM_EMAIL` domain (DNS work — see `INSTALL.md`)
- [ ] `BRAND_FOOTER_ADDRESS` set if sending any non-transactional emails

## Storage strategy

Two valid approaches:

**Env vars (recommended for single-brand SaaS — CORE / OSM today):**
- Simple. No DB schema. No admin UI required.
- Changing brand requires a redeploy.
- Trade-off: not feasible if non-engineers need to tune branding.

**`brand_config` table (recommended for multi-brand SaaS — OCIDM Connect Framework style):**
- Schema: `id`, `tenant_id` (FK), `product_name`, `logo_url`, `primary_color`, …, `created_at`, `updated_at`.
- Loader checks tenant context, falls back to env defaults.
- Admin UI for non-engineer brand operators.
- Trade-off: more complexity; needed only when one deployment hosts multiple brands.

The module ships with env-var defaults as the v0.1.0 baseline. A `brand_config` table is **not** included — consumers add one if they need multi-tenancy.

## Reference

This catalog is the same content as Part 2 of the original module spec (O-Brain `OCIDM EMAIL MODULE Part 2 of 2`), normalized for module-repo use.
