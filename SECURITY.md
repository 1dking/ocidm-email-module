# SECURITY.md — Architectural Rules

These 12 rules are **non-negotiable**. Any port of this module — to any stack — must obey them. Violating any one creates a real security gap. Each rule is followed by the threat it defends against and the implementation pattern.

The rules are extracted verbatim from the module's source-of-truth specification (Part 1 of the OCIDM Email Module reference). The reference implementation at [reference-impl/fastapi/](reference-impl/fastapi/) demonstrates each rule in code.

---

## 1. Template overrides use `{placeholder}` syntax — NEVER Jinja2 in user input

**What:** System default templates use Jinja2 (server-controlled). Admin overrides use simple string substitution with `{placeholder}` syntax only. There is no Jinja2 evaluator on the override path.

**Defends against:** Attribute walks via `{{ user.password }}`, `{{ config.SECRET_KEY }}`, server-side template injection that leads to arbitrary attribute access or code execution.

**Pattern:** The renderer renders the Jinja2 system default first to produce the baseline HTML. The override (if present) is plain string substitution: `body.replace("{user_name}", html.escape(ctx["user_name"]))`. No `Template(override).render(...)` ever.

---

## 2. ALWAYS HTML-escape on placeholder injection

**What:** Every value substituted into a template via `{placeholder}` is HTML-escaped first.

**Defends against:** Stored XSS where an admin (or a compromised admin account) crafts a template body containing `{user_email}` and the user's email is `<script>alert(1)</script>@example.com`.

**Pattern:** `html.escape(value)` (Python) or `String.prototype.replace(/[&<>"']/g, …)` (JS) before substitution. Never raw substitution. Even fields that "should be safe" (user_name, etc.) are escaped — defense in depth.

---

## 3. Email send failures NEVER block primary operations

**What:** Every `send_email()` call is wrapped in try/except. Account creation, password change, payment confirmation, etc. all succeed even if the email send fails. The failure is logged + surfaced to an admin dashboard + the user's request completes successfully.

**Defends against:** Cascading failures where an SMTP outage takes down user signups, blocks password resets, prevents payment processing. Email is a notification, not a transaction.

**Pattern:** Two-phase commit pattern. Phase 1: persist the primary state (user row, password change, invoice). Phase 2: attempt the email send. Phase 1 success returns to the caller; Phase 2 failure is logged but not propagated.

---

## 4. Password reset tokens are SINGLE-USE

**What:** Each token has a `used_at` column (nullable timestamp). Token validation requires `used_at IS NULL`. Confirmation sets `used_at = NOW()` atomically with the password change.

**Defends against:** Token replay attacks. Once a reset link is used, even if the URL leaks (browser history, ISP logs, MITM on misconfigured TLS), it cannot be reused.

**Pattern:** `UPDATE password_reset_tokens SET used_at = NOW() WHERE token_hash = $1 AND used_at IS NULL RETURNING user_id` — atomic check-and-set. The application then changes the password using the returned user_id. If the UPDATE returned 0 rows, the token was already used or never existed.

---

## 5. Password reset NO-ENUMERATION

**What:** The forgot-password endpoint always returns the same response regardless of whether the email belongs to a registered user. "If that email exists, a reset link has been sent."

**Defends against:** Email enumeration. An attacker should not be able to use the password reset form to discover whether a given email is registered.

**Pattern:** Lookup the user. If found, generate a token and send the email. If not found, sleep a small randomized interval to match the lookup+send timing (the rate limit also helps mask this). In both cases, return the same response body.

---

## 6. Password reset RATE LIMIT by EMAIL not IP+email

**What:** Rate limit is keyed on the submitted email address only, not (IP, email) or IP alone. Default: 3 per email per hour.

**Defends against:** (a) Spam: an attacker repeatedly requests resets for a victim's email to flood their inbox. (b) Bypass: rate-limiting by IP is unreliable when requests pass through a reverse proxy (the proxy IP rate-limits all users).

**Pattern:** `password_reset_tokens` has `(email, created_at)` indexed. The initiate handler runs `SELECT COUNT(*) FROM password_reset_tokens WHERE email = $1 AND created_at > NOW() - INTERVAL '1 hour'` before generating a new token. If >= 3, return the same no-enumeration response without sending.

---

## 7. Password reset invalidates ALL sibling tokens + ALL refresh tokens on confirm

**What:** When a password reset is confirmed (password actually changed), the application:
1. Marks the just-used token as `used_at = NOW()`.
2. Marks all OTHER outstanding password reset tokens for that user as `used_at = NOW()`.
3. Deletes (or marks revoked) every active refresh token for that user.
4. Optionally fires a `password_changed` notification email.

**Defends against:** Simultaneous-session takeover. If an attacker had quietly captured an old session (via XSS, stolen device, etc.) and the user resets their password to evict the attacker, the attacker's session must be terminated. Otherwise the password change is a no-op for security purposes.

**Pattern:** Single transaction: change password → mark sibling tokens used → delete refresh tokens → emit notification. If any step fails, the whole transaction rolls back.

---

## 8. SMTP credentials encrypted at rest

**What:** `smtp_configs.password_encrypted` stores Fernet-encrypted (or AES-256-GCM equivalent) ciphertext, not plaintext. The encryption key lives in an `ENCRYPTION_KEY` environment variable. The plaintext password is never logged and never returned in API responses (return a masked `••••••••` placeholder instead).

**Defends against:** Database compromise yielding plaintext SMTP credentials, which an attacker would use to send phishing emails as the victim's domain. Log leakage exposing credentials in observability tooling.

**Pattern:** Single shared helper (`core/encryption.py` in the FastAPI reference) handles encrypt/decrypt. All callers go through it. API serializer for `SmtpConfig` always returns `password_encrypted: "••••••••"` on read.

---

## 9. Token hashes stored, never plaintext tokens

**What:** When a password reset token is created, the application generates the random token (e.g. 32 bytes hex), emails the plaintext to the user, and stores only `SHA-256(token)` in the DB. Validation hashes the submitted token and compares to the stored hash.

**Defends against:** Database compromise yielding all currently-valid reset tokens, which an attacker would immediately use against the corresponding accounts.

**Pattern:** `token_hash = sha256(token).hexdigest()`. `INSERT INTO password_reset_tokens (token_hash, user_id, expires_at) VALUES (...)`. On confirm: `SELECT * FROM password_reset_tokens WHERE token_hash = sha256(submitted_token) AND used_at IS NULL AND expires_at > NOW()`.

---

## 10. Welcome email failure NEVER blocks account creation

**What:** The user's account row is committed to the database BEFORE the welcome email attempt. If the welcome email fails, the account exists and the user can log in; the failed send is logged.

**Defends against:** SMTP outages preventing signups. Race conditions where the email send hangs and the request times out, leaving the user uncertain whether their account exists.

**Pattern:** Same two-phase commit as rule 3, applied specifically to the register flow.

---

## 11. Admin-invite returns `invite_link` in response even when `send_invite=true` succeeds

**What:** The admin-invite endpoint always returns the invite URL in its response body. If the email send succeeded, the admin still has a manual fallback (Slack DM, in-person handoff). If the email send failed silently, the admin has the URL.

**Defends against:** Silent failures in delivery (SMTP misconfiguration, bounce, spam filter) leaving invited users with no way to access the system.

**Pattern:** `return {"invite_link": f"{APP_BASE_URL}/invite/{token}", "email_sent": email_send_attempted_ok}`. The admin UI shows both: a "Copy invite link" button and a "Email sent ✓" / "Email failed: <reason>" indicator.

---

## 12. SMTP "Send Test Email" sends to AUTHENTICATED USER'S email, not arbitrary recipient

**What:** The "Send Test Email" button in the SMTP settings UI sends to the email address of the currently authenticated user. It does NOT accept a recipient field in the request body.

**Defends against:** Abuse where an attacker uses the test endpoint as a spam vector — repeatedly POSTing test sends to victim addresses to fill their inbox or run phishing campaigns through the victim's SMTP.

**Pattern:** Server-side, the handler reads `request.user.email` and uses that as the To address. Any client-supplied recipient is ignored.

---

## Companion rules (not numbered, but binding)

- **No PII in logs.** `email_send_log.recipient_email` is acceptable (it's part of the audit trail by design). Password reset tokens — even hashed — must never appear in logs. Request bodies for /reset-password must be filtered out of structured logs.
- **RLS on every user-data table.** `smtp_configs`, `email_template_overrides`, `password_reset_tokens` are all user-scoped. Each gets a Row-Level-Security policy that limits SELECT/UPDATE/DELETE to rows where `user_id = current user`.
- **Encryption key rotation.** `ENCRYPTION_KEY` rotation requires a re-encrypt migration. Document the rotation procedure in the consumer project's runbook.

---

## Verification

The 7-step verification gate at [spec/tests/verification-gate.md](spec/tests/verification-gate.md) covers every rule above with a manual check. Automated test scenarios live at [spec/tests/scenarios/](spec/tests/scenarios/).
