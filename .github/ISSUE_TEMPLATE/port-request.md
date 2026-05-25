---
name: New stack port
about: Propose or contribute a reference implementation in a new stack (Rails, Go, Elixir, etc.)
title: "Port: <stack-name>"
labels: port-request
---

## Stack
<!-- e.g. Ruby on Rails 8 + Sidekiq, Go + sqlc, Elixir + Phoenix -->

## Why this stack
<!-- What OCIDM product (or external project) needs this port? -->

## Coverage scope
<!-- Which parts of the spec will the port cover? Check all that apply -->

- [ ] SMTP config (CRUD + test send)
- [ ] Password reset flow (initiate + confirm)
- [ ] Welcome email
- [ ] Admin invite + invite-link fallback
- [ ] Notification channel
- [ ] Two-tier templates (system default + {placeholder} override)
- [ ] Admin SMTP Settings UI
- [ ] Admin Email Templates UI

## Architectural rules — confirm all 12 are honored
<!-- Each port MUST satisfy all 12 rules in SECURITY.md. Link to the file/line where each is implemented. -->

| Rule | File:line |
|------|-----------|
| 1. Template overrides use {placeholder}, never Jinja2 | |
| 2. HTML-escape on placeholder injection | |
| 3. Email failures never block primary operations | |
| 4. Password reset tokens single-use | |
| 5. Password reset no-enumeration | |
| 6. Rate limit by email, not IP | |
| 7. Reset confirm invalidates sibling tokens + refresh tokens | |
| 8. SMTP credentials encrypted at rest, masked in API | |
| 9. Token hashes stored, never plaintext | |
| 10. Welcome email failure never blocks account creation | |
| 11. Admin-invite returns invite_link in response | |
| 12. SMTP test send goes to authenticated user only | |

## Verification gate
<!-- Have all 7 steps in spec/tests/verification-gate.md been walked? -->

- [ ] Yes, all 7 pass
- [ ] No — explain which fail and why
