# Placeholder catalog

The list of `{placeholder}` variables admins may use in template overrides, keyed by template slug. The renderer **validates against this list** before substitution — any unknown placeholder renders as literal text (`{whatever}`) so the error is visible in QA, not silent.

Per Rule 1, this list applies to **admin overrides only**. The system default templates use Jinja2 (`{{ var }}`) and may reference additional variables (e.g. brand variables for layout, `year` for the footer copyright).

Per Rule 2, every value substituted into the body via these placeholders is HTML-escaped server-side. The escape is non-negotiable, even for "safe" fields like `{user_name}`.

---

## welcome
**Fires:** on register, on admin-invite acceptance.

| Placeholder | Description |
|---|---|
| `{user_name}` | Display name (or email if name missing) |
| `{user_email}` | The new user's email address |
| `{product_name}` | From `BRAND_PRODUCT_NAME` |
| `{login_url}` | `{APP_BASE_URL}/login` |
| `{onboarding_url}` | `{APP_BASE_URL}/dashboard` (or wherever the consumer's onboarding checklist lives) |
| `{support_email}` | From `BRAND_SUPPORT_EMAIL` |

---

## password_reset
**Fires:** on forgot-password request (rate-limit-pass + user-found path).

| Placeholder | Description |
|---|---|
| `{user_name}` | Display name |
| `{reset_url}` | `{APP_BASE_URL}/auth/password-reset/confirm/{token}` |
| `{expires_in}` | Human-readable expiry, e.g. `"1 hour"` |
| `{product_name}` | From `BRAND_PRODUCT_NAME` |
| `{support_email}` | From `BRAND_SUPPORT_EMAIL` |

---

## admin_invite
**Fires:** when admin creates a user with `send_invite=true`.

| Placeholder | Description |
|---|---|
| `{invitee_name}` | Display name of the invited user (may be empty if admin didn't supply) |
| `{inviter_name}` | Display name of the admin who issued the invite |
| `{organization_name}` | Workspace / company name (consumer-specific; pass empty if not applicable) |
| `{invite_url}` | `{APP_BASE_URL}/invite/{token}` |
| `{product_name}` | From `BRAND_PRODUCT_NAME` |
| `{support_email}` | From `BRAND_SUPPORT_EMAIL` |

---

## password_changed
**Fires:** after a successful password reset confirm (Rule 7 fire site).

| Placeholder | Description |
|---|---|
| `{user_name}` | Display name |
| `{changed_at}` | UTC timestamp string, e.g. `"2026-05-24 18:32 UTC"` |
| `{product_name}` | From `BRAND_PRODUCT_NAME` |
| `{support_email}` | From `BRAND_SUPPORT_EMAIL` |

---

## generic_notification
**Fires:** for any registered notification event where the user has the email channel enabled.

| Placeholder | Description |
|---|---|
| `{user_name}` | Display name |
| `{event_title}` | Short title of the event (the line that goes in the inbox bell) |
| `{event_body}` | Free-text body (whitespace-preserved in the template) |
| `{action_url}` | Optional CTA link |
| `{action_label}` | CTA button label, e.g. `"Open in app"` |
| `{type_label}` | Human-readable label for the notification type, e.g. `"comment mentions"` |
| `{product_name}` | From `BRAND_PRODUCT_NAME` |
| `{preferences_url}` | Link to the user's notification preferences page |

---

## test_email
**Fires:** when an admin clicks "Send Test Email" in SMTP Settings (Rule 12: always sent to the authenticated user's email, never a client-supplied recipient).

| Placeholder | Description |
|---|---|
| `{product_name}` | From `BRAND_PRODUCT_NAME` |

---

## Cross-cutting placeholders (available in every template via the layout)

These are rendered by `base_layout.html` from environment variables; admins don't reference them directly, but they appear in every rendered email and are listed here for completeness:

- `brand_product_name`, `brand_logo_url`, `brand_primary_color`, `brand_accent_color`, `brand_text_color`, `brand_bg_color`, `brand_button_bg`, `brand_button_text`, `brand_footer_address`, `year`
