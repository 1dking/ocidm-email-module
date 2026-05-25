# Flow: welcome email

Fires on **register** and **admin-invite acceptance**.

## Triggers

### A. Register
```
POST /api/auth/register { email, password, full_name } → 201

1. Validate input
2. Hash password
3. INSERT users (...)   ← phase 1: account exists
4. COMMIT
5. send_email('welcome', {user_name, user_email, login_url, ...}, user.id)
   ├─ try/except per Rule 10
   ├─ on failure: log "welcome.email_send_failed user_id=... err=..."
   └─ DO NOT raise — return 201 to caller anyway
```

### B. Admin invite acceptance
```
POST /api/auth/invite/accept { token, password } → 200

1. Validate invite token (separate flow — see admin-invite.md for issuance)
2. INSERT users (...) or UPDATE if invited record exists
3. COMMIT
4. send_email('welcome', {user_name, ...}, new_user.id)
   └─ same try/except / log / don't-raise as above
```

## Bound rules

- **Rule 10: welcome failure never blocks account creation.** Phase 1 (the user row commit) happens before any SMTP attempt.
- **Rule 3:** generic try/except wrap.

## Context payload

```
ctx = {
    "recipient":      user.email,
    "user_name":      user.full_name or user.email,
    "user_email":     user.email,
    "product_name":   BRAND_PRODUCT_NAME,
    "login_url":      f"{APP_BASE_URL}/login",
    "onboarding_url": f"{APP_BASE_URL}/dashboard",  # or wherever onboarding lives
    "support_email":  BRAND_SUPPORT_EMAIL,
}
```

## Why two-phase commit matters

If SMTP is down and the welcome email send blocks for 30s before timing out, a single-phase implementation has two failure modes:

1. **Naive:** the whole register request times out. Browser shows error. User retries → email collision → "account already exists" → user confused. Account is created but user doesn't know.
2. **Better:** register returns success even if email times out. User logs in successfully without the welcome email; they may request a resend from the admin UI later.

The spec mandates the second behavior. Welcome email is a nicety. Account creation is the contract.
