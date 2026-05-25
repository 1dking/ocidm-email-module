# Flow: admin invite

An admin creates a user account on behalf of someone else. If `send_invite=true`, an email is sent with a setup link. Either way, the response body includes the `invite_link` so the admin can fall back to manual delivery (Rule 11).

## Endpoint

```
POST /api/admin/users { email, full_name, role, send_invite } → 201
```

(The endpoint path is consumer-specific. CORE will use `/api/admin/users/invite` or similar. The flow contract below is what matters.)

## Sequence

```
1. Validate admin caller has permission (consumer-side auth)
2. Validate body (email format, role allowed, etc.)
3. Check duplicate: if user already exists with this email → 409
4. Generate raw_invite_token = secrets.token_urlsafe(64)
5. invite_token_hash = sha256(raw_invite_token).hexdigest()    ← Rule 9 (same as reset tokens)
6. INSERT users (
       email, full_name, role,
       hashed_password = NULL,           ← user sets on first accept
       is_active = FALSE,                ← gated on accept
       invite_token_hash = invite_token_hash,
       invite_expires_at = NOW() + 72h
   )                                                            ← phase 1: account exists
7. COMMIT
8. invite_url = f"{APP_BASE_URL}/invite/{raw_invite_token}"
9. email_send_attempted = False
   email_send_ok = False
   if send_invite is True:
       email_send_attempted = True
       try:
           send_email('admin_invite', {
               invitee_name: full_name or email,
               inviter_name: caller.full_name,
               organization_name: caller.organization_name or "",
               invite_url: invite_url,
               product_name, support_email,
               recipient: email,
           }, user.id)
           email_send_ok = True
       except Exception as exc:
           logger.exception("admin_invite.email_send_failed ...")
           email_send_ok = False
           # DO NOT raise — Rule 3
10. return 201 {
       user_id: user.id,
       invite_link: invite_url,             ← always present, Rule 11
       email_sent: email_send_attempted and email_send_ok,
       email_send_attempted: email_send_attempted,
    }
```

## Admin UI surface

The admin form has a `[ ] Send invite email` checkbox (default checked) and shows both the result indicators on success:

```
✓ User created
✓ Invite email sent to alice@example.com
  [📋 Copy invite link]    https://app.ocidm.io/invite/abc123...
```

Or, on email failure:

```
✓ User created
✗ Invite email failed: SMTPAuthenticationError
  [📋 Copy invite link]    https://app.ocidm.io/invite/abc123...
  Share this link manually until SMTP is fixed.
```

Per Rule 11 the link is always shown, regardless of email send status. The admin always has a fallback.

## Accept flow

```
GET /invite/{raw_token}     ← UI page
POST /api/auth/invite/accept { token, password } → 200

1. invite_token_hash = sha256(token).hexdigest()
2. SELECT users WHERE invite_token_hash = $1 AND invite_expires_at > NOW() AND is_active = FALSE
   └─ not found: 400 (generic message)
3. UPDATE users SET
       hashed_password = hash(password),
       is_active = TRUE,
       invite_token_hash = NULL,
       invite_expires_at = NULL,
       activated_at = NOW()
4. COMMIT
5. send_email('welcome', ctx, user.id)    ← same as register flow
6. Issue session tokens
7. return 200 { access_token, refresh_token } for auto-login
```

## Bound rules

- **Rule 3:** SMTP failure never blocks the user-creation response.
- **Rule 9:** invite tokens stored as hashes, not plaintext.
- **Rule 11:** `invite_link` always in response body, regardless of email send status.

## Notes for the OSM extraction

OSM has TWO admin-invite endpoints: `auth/router.py` (caller is org admin) and `platform_admin/router.py` (caller is platform admin). The module extraction treats both as the same flow with a different permission check — the email send + link generation logic is identical. The `/reference-impl/fastapi/` port consolidates to one `send_admin_invite_email(...)` helper that both endpoints call.

OSM's invite token expiry is 72 hours (per the `invite.html` template copy: "This link expires in 72 hours"). The spec inherits this default. Consumers may shorten it (more secure) but should not extend without justification.
