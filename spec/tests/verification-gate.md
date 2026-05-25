# Verification gate

7 manual steps to walk after install, before going live. Each step exercises a specific architectural rule end-to-end.

## Prerequisites

- Deployed on staging (NOT a local dev DB — staging exercises the real SMTP path)
- Admin user account created
- A receiving mailbox you control for the test addresses (Gmail / Fastmail / etc — does NOT have to be the SMTP_FROM_EMAIL domain)
- SPF + DKIM verified for SMTP_FROM_EMAIL domain (check with [mxtoolbox.com](https://mxtoolbox.com))

## The 7 steps

### 1. SMTP config save

- Settings → SMTP → "Add Config"
- Enter Dreamhost (or other SMTP provider) credentials
- Save
- **Verify:**
  - DB row in `smtp_configs` exists for your user
  - `encrypted_password` column does NOT contain plaintext (open it in psql — it should look like a Fernet token `gAAAAA...` or AES-GCM bytes, not your actual password)
  - API GET response for the config returns the password field as `••••••••` (Rule 8 — masked)

### 2. SMTP test send

- Click "Send Test Email" button in SMTP Settings
- **Verify:**
  - Test email arrives in YOUR (admin's) inbox at the email address registered on your user account
  - Email content reflects all BRAND_* variables (logo, product name, primary color)
  - Try sending to a different recipient by editing the request body in DevTools (Rule 12 defense). The endpoint MUST ignore the client-supplied recipient and still send to your own address. If a different recipient receives the test, Rule 12 is broken.

### 3. Password reset — happy path

- Log out
- Forgot password → enter your email
- **Verify:**
  - 200 returned (no error message even though success is implied)
  - Email arrives in your inbox with a "Reset My Password" button
  - Email content reflects brand variables
- Click the reset link → reaches the confirm UI
- Enter a new password → submit
- **Verify:**
  - Automatically logged in, redirected to dashboard (Rule 7 partial: session re-issued)
  - `password_changed` email arrives in your inbox shortly after (Rule 7 fire site)
  - Old refresh tokens are revoked: in another browser tab where you were still logged in (before the reset), refreshing the session should fail and force re-login

### 4. Password reset — no-enumeration

- Log out
- Forgot password → enter a fake email like `nobody@nope.example`
- **Verify:**
  - Same 200 response as the real email (Rule 5)
  - No email lands anywhere
  - Latency is within a reasonable window of the real-email request (note any large gap — that's the timing-attack surface from `password_reset.md`)

### 5. Password reset — rate limit

- Log out
- Forgot password → enter your real email 4 times in rapid succession
- **Verify:**
  - All 4 requests return 200 (no leak of "you've been rate-limited" — Rule 6 keeps the no-enumeration response)
  - Only the first 3 actually send emails
  - DB shows only 3 rows in `password_reset_tokens` for this user within the last hour

### 6. Admin invite + invite_link fallback

- Admin Users → Invite new user → enter email + `send_invite=true`
- **Verify:**
  - Response body contains `invite_link` (Rule 11 — always present)
  - Invitee receives a branded invite email with a "Set Up My Account" button
- Now repeat with a deliberately broken SMTP config (temporarily change `smtp_configs` row to an invalid host):
- **Verify:**
  - Response body STILL contains `invite_link` (Rule 11)
  - `email_sent: false` flag in response
  - Admin UI surfaces "Email failed — share this link manually" with the link

### 7. Email Templates override

- Settings → Email Templates → click `welcome` template
- Edit the subject to something distinctive: `"My custom welcome — {product_name}"`
- Click "Send test" → an email arrives at your address
- **Verify:**
  - Subject line is the custom one
  - Body is the system default (no body override was set)
  - The reveal panel in the UI shows the system default for comparison
- Now also edit the body with a `{placeholder}` injection attempt:
  - Subject: `"Hi {{ user.password }}"` (try Jinja2 syntax)
- **Verify:**
  - The literal text `{{ user.password }}` renders in the email body, NOT an attribute walk that exposes any field (Rule 1)
- Now try injecting HTML in the body:
  - Body: `"Hi {user_name}, <script>alert(1)</script>"`
- **Verify:**
  - The literal text `<script>alert(1)</script>` renders as plain text in the email source (Rule 2 — escaped)

## Pass criteria

All 7 steps pass. Any failure is a blocker — do not promote to production until resolved.

If you discover a new failure mode during the gate, add it to this document so the next port catches it earlier.
