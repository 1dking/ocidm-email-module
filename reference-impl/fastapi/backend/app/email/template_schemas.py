"""Schema for editable email templates.

Each entry declares:
  - ``label``: human-readable name shown in the Settings UI
  - ``description``: when this template fires
  - ``default_subject``: subject when no override is set
  - ``variables``: list of ``{placeholder}`` names the admin may use
                   in the body / subject override. Validated server-
                   side so admins can't reference variables we never
                   pass in (those would render as the literal text
                   "{whatever}" and look broken).
  - ``allows_body_override``: True for every template the module ships
                   with at v0.1.0. Subject override is always allowed.
                   (False is reserved for consumer-extended templates
                   that rely on structured Jinja2 content like
                   line-item tables — invoice/estimate/payment_reminder
                   in OSM. Those are out-of-scope for the module.)
  - ``warnings``: optional list of strings shown in the editor UI.

Single source of truth for both the validator and the admin UI.

EXTRACTED FROM OSM (template_schemas.py) — kept only the 5 in-scope
slugs. OSM-specific slugs dropped (estimate, invoice,
payment_confirmation, payment_reminder — those stay in PORTABLE
ACCOUNTING MODULE).

Slug renames vs OSM:
  - OSM "invite"       → "admin_invite"      (matches /spec/templates/)
  - OSM "notification" → "generic_notification" (matches /spec/)
  - "password_changed" added (Rule 7 fire site — not in OSM)

Placeholder names normalized vs OSM (matches /spec/placeholders.md):
  - "company_name" (OSM) → "product_name" (spec / brand-aligned)
  - "full_name" (OSM invite) → "invitee_name" (spec)
  - admin_invite adds "inviter_name", "organization_name",
    "invite_url" (spec; OSM used "invite_link")
"""
from __future__ import annotations

from typing import TypedDict


class TemplateSchema(TypedDict, total=False):
    label: str
    description: str
    default_subject: str
    variables: list[str]
    allows_body_override: bool
    warnings: list[str]


# template_key -> schema
TEMPLATES: dict[str, TemplateSchema] = {
    "password_reset": {
        "label": "Password reset",
        "description": "Sent when a user requests a password reset link.",
        "default_subject": "Reset your password",
        "variables": [
            "user_name", "reset_url", "expires_in", "product_name", "support_email",
        ],
        "allows_body_override": True,
    },
    "admin_invite": {
        "label": "Team invitation",
        "description": "Sent when an admin creates a user with send_invite=true.",
        "default_subject": "You're invited to {product_name}",
        "variables": [
            "invitee_name", "inviter_name", "organization_name",
            "invite_url", "product_name", "support_email",
        ],
        "allows_body_override": True,
    },
    "welcome": {
        "label": "Welcome email",
        "description": (
            "Sent after a user completes registration or accepts an "
            "admin invite — gives them a friendly nudge toward the "
            "onboarding checklist on the dashboard."
        ),
        "default_subject": "Welcome to {product_name}",
        "variables": [
            "user_name", "user_email", "product_name",
            "login_url", "onboarding_url", "support_email",
        ],
        "allows_body_override": True,
    },
    "password_changed": {
        "label": "Password changed",
        "description": (
            "Sent after a successful password reset (Rule 7 fire site). "
            "Audit-visible security signal so users notice unexpected "
            "password changes."
        ),
        "default_subject": "Your {product_name} password was changed",
        "variables": [
            "user_name", "changed_at", "product_name", "support_email",
        ],
        "allows_body_override": True,
    },
    "generic_notification": {
        "label": "Notification (email channel)",
        "description": (
            "Sent for any registered notification event where the user "
            "has the email channel enabled."
        ),
        "default_subject": "[{product_name}] {event_title}",
        "variables": [
            "user_name", "event_title", "event_body", "action_url", "action_label",
            "type_label", "product_name", "preferences_url",
        ],
        "allows_body_override": True,
    },
    "test_email": {
        "label": "SMTP test email",
        "description": (
            "Sent by the 'Send Test Email' button in SMTP Settings. "
            "Always sent to the authenticated user's email (Rule 12 — "
            "the recipient is never client-supplied)."
        ),
        "default_subject": "SMTP test from {product_name}",
        "variables": ["product_name"],
        "allows_body_override": True,
    },
}


def get_schema(template_key: str) -> TemplateSchema | None:
    return TEMPLATES.get(template_key)


def template_keys() -> list[str]:
    """All editable template keys, in the order the UI should show them."""
    return list(TEMPLATES.keys())
