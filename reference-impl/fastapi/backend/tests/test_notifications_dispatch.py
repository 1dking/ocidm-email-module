"""Tests for the notification dispatch helpers.

⚠ MAJOR CHANGES VS OSM SOURCE:
OSM's `notifications/dispatch.py` is for IN-APP notifications +
WebSocket push (notify_user, notify_admins functions creating
Notification rows). That's NOT the email channel. The module's
notifications/dispatch.py is a fresh Pattern A reference for the
EMAIL channel only — it exposes `dispatch_to_email`, not `notify_user`
or `notify_admins`.

OSM's in-app dispatcher is a consumer concern (the consumer owns the
in-app inbox, push subscriptions, multi-channel fan-out). These tests
have been REPLACED with email-channel-only coverage. The full in-app
test surface lives in the consumer project alongside their own
notifications module.

The email-channel coverage is in test_notification_email_channel.py.
This file exists only to document the OSM→module mapping for
extraction-narrative continuity. It has no test functions.

# TODO consumer-bound: if your consumer ports OSM's in-app dispatcher,
# write the in-app notification tests in your project's test tree.
# The module reference is intentionally email-only.

See: spec/flows/notification-channel.md, file docstring in
backend/app/notifications/dispatch.py.
"""
# Intentionally no test functions — see module docstring above.
