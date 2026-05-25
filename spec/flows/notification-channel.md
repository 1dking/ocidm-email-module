# Flow: notification channel

The email channel for any notification event the consumer registers. Two implementation patterns — both valid; pick per scale and team preference.

## Trigger

The notification dispatcher is called for any event that has email as an enabled channel for the recipient user.

```
dispatch_notification(
    event_slug: str,           # e.g. "comment.mention"
    user_id: UUID,             # recipient
    ctx: dict,                 # event-specific payload
)
```

The dispatcher resolves which channel(s) to deliver to (in-app inbox / email / push / SMS) based on per-user notification preferences. This spec covers the **email channel** — other channels are consumer concerns.

## Pattern A — code handlers (OSM pattern, recommended for ≤ ~10 event types)

Events are defined as constants in code. The dispatcher has a per-event handler that maps to a template slug + builds the context.

```python
# notifications/dispatch.py
EVENT_HANDLERS = {
    "comment.mention": lambda ctx: {
        "template_slug": "generic_notification",
        "render_ctx": {
            "event_title": f"You were mentioned by {ctx['author_name']}",
            "event_body":  ctx['comment_text'],
            "action_url":  f"{APP_BASE_URL}/comments/{ctx['comment_id']}",
            "action_label": "View comment",
            "type_label":  "mentions",
        }
    },
    "user.password_changed": lambda ctx: {
        "template_slug": "password_changed",
        "render_ctx": {
            "user_name":   ctx['user_name'],
            "changed_at":  ctx['changed_at'],
        }
    },
    # ... one per event ...
}

def dispatch_to_email(event_slug, user_id, ctx):
    handler = EVENT_HANDLERS.get(event_slug)
    if handler is None:
        logger.warning("dispatch.unknown_event slug=%s", event_slug)
        return
    spec = handler(ctx)
    send_email(spec["template_slug"], {**spec["render_ctx"], "recipient": user.email}, user_id)
```

**Trade-offs:**
- Adding an event = code change + deploy.
- Discoverable in source. Type-checkable.
- Better for small event sets where engineers own the event catalog.

## Pattern B — registry table (recommended for ≥ ~10 event types or non-engineer event ops)

The `notification_events` table (see [spec/schema.sql](../schema.sql) — currently commented out) maps event_slug → default_template_slug. The dispatcher reads from the table; admin UI manages it.

```python
# notifications/dispatch.py
def dispatch_to_email(event_slug, user_id, ctx):
    event = db.query(NotificationEvent).filter_by(event_slug=event_slug, is_active=True).first()
    if event is None:
        logger.warning("dispatch.unknown_or_inactive_event slug=%s", event_slug)
        return
    send_email(event.default_template_slug, {**ctx, "recipient": user.email}, user_id)
```

The context dict must match the placeholders for the resolved template — usually constructed by the caller, since the caller knows the event semantics.

**Trade-offs:**
- Adding an event = INSERT statement.
- Admin can disable a noisy event class without a deploy.
- Risk: caller passes a ctx that doesn't match the template's placeholders → unknown placeholders render as literal `{whatever}` (visible in QA, not silent — see Rule 1 catalog validation in the renderer).

## Per-user preferences (out of scope)

Whether the user has email enabled for this event class is a **per-user notification preference** check the consumer owns. Pattern:

```python
def dispatch_notification(event_slug, user_id, ctx):
    prefs = get_notification_preferences(user_id, event_slug)
    if prefs.in_app: create_inbox_row(...)
    if prefs.email:  dispatch_to_email(event_slug, user_id, ctx)
    if prefs.push:   send_push(...)
```

The `notification_preferences` table itself is consumer-owned (see Ambiguity G in the extraction plan — preferences are intentionally **excluded** from the module to keep scope tight). The module just provides the email-channel side of the dispatch.

## Bound rules

- **Rule 3:** dispatch failures never propagate. The bell-icon in-app notification still appears even if the email fails.

## Recommendation for v0.1.0 consumers

- **CORE, Arivio (single-product Next.js SaaS):** start with Pattern A. Promote to B if/when the event catalog crosses ~10 event types and non-engineers want to manage them.
- **OSM (the source):** uses Pattern A. The dispatch.py file is ~80 lines, well within the comfort zone for that pattern.
- **Multi-tenant platform with white-label events:** Pattern B from day one. Per-tenant event activation is easier with a table than with code conditionals.
