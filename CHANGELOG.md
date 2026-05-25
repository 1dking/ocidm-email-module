# Changelog

All notable changes to the OCIDM Email Module are recorded here. Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Version numbers follow SemVer.

## [0.1.0] — 2026-05-25

Initial extraction. Module ships `/spec/` + `/reference-impl/fastapi/` + `/examples/render-templates.mjs`.

### Commits (this release)
1. `e8aa87f` — repo skeleton + governance docs
2. `d747c7f` — spec authoring (schema, templates, flows, brand/env vars)
3. `d67352b` — fastapi reference backend (12 Python files + 3 Alembic migrations)
4. `71fe37a` — fastapi reference frontend + tests (5 React/Vite files + 8 test files + conftest)
5. `7295ac7` — sub-step 5 prep (admin invite disclaimer, fixture rename completeness)
6. _(this commit)_ — v0.1.0 verification gate passed + render-templates smoke script

### Provenance
- **Source product:** OSM (Operating System for Money), `accountant.ocidm.io`
- **OSM HEAD at extraction:** `a05e6c64de8d0d1ae5da450640bcb2ba16237ee2` (2026-05-24)
- **OSM historical email-system ship commits** (when the source code was originally written):
  - `3180bb5` (2026-05-17, Tier 1A-1D password reset + SMTP + notifications + admin invite)
  - `4bd2bb3` (2026-05-17, Tier 2 editable email template overrides)
  - `0eea530` (2026-05-17, Tier 3 welcome email on register + admin-invite)
- **Extraction discipline:** OSM source treated as read-only throughout. All extraction reads mirrored to `/tmp/osm-extract-source/` per the extraction plan's read-only constraint amendment.
- **Extraction performed by:** CORE harness (Claude Opus 4.7)

### Spec faithfulness decisions (vs Part 1 idealized spec)
- `email_send_log` table → **deferred to v1.1**; v0.1.0 documents OSM's structured app-level logging pattern as the v1 substitute (Ambiguity A.1, option γ)
- `notification_events` table → **both patterns documented**; consumer chooses code-handlers (Pattern A) or registry-table (Pattern B) (Ambiguity A.2, option γ)
- `password_changed` template → **authored fresh** in module — OSM did not ship this template even though Rule 7 fires it (Ambiguity A.3, option β)
- Frontend component extraction (`PlaceholderChip`, `EmailTemplatePreview` from Part 1) → **deferred to first Next.js port** (UX lives inline in `SmtpSettings.tsx` / `EmailTemplatesSettings.tsx` in OSM; not worth synthesizing a separate component for the FastAPI reference)

### Spec deviations fixed at extraction (3)
Three OSM behaviors deviate from this spec. The reference port corrects all three.

1. **Rule 9 fix (token hashing).** OSM stores plaintext password reset tokens in `password_reset_tokens.token`. Spec mandates SHA-256 hash storage. Reference port stores `token_hash`, emails the plaintext. See `reference-impl/fastapi/README.md` "Rule 9 fix applied at extraction" + the OSM→spec migration in `spec/flows/password-reset.md`.
2. **Rule 12 fix (test-send recipient).** OSM's SMTP `/test` endpoint accepts an arbitrary `to_email` field — a spam-vector / phishing-relay risk. Spec mandates the recipient is always the authenticated user, server-controlled. Reference port removes the field from the schema + UI; backend reads `request.user.email`. See `reference-impl/fastapi/README.md` "Rule 12 fix applied at extraction".
3. **AdminInvitePage.tsx (fresh authored).** OSM has the admin-invite backend endpoint but no React UI for it. Reference port authors the page fresh against the spec contract: POST `/api/auth/admin/users` → handle `invite_link` per Rule 11 → show email-success/fail state.

### OSM upstream remediation followups (logged separately to O-Brain)
Both Rule 9 and Rule 12 are production security gaps in OSM. The fixes ship in this reference but OSM itself is not patched (read-only constraint). Tracked as separate workstreams:
- O-Brain thought `9b02591e-f3bc-46ca-9cd0-0bf6086ef823` — Rule 9 plaintext token storage in OSM
- O-Brain thought `bf442ad7-e89e-4a01-86fd-9faf89246e74` — Rule 12 arbitrary recipient in OSM SMTP /test

### Verification gate (all 8 steps green)
1. Schema validity (sqlite3 dry-parse, PG types substituted) — **8/8 statements parse**, 3 tables + 5 indexes created
2. Template rendering (`examples/render-templates.mjs`) — **6/6 sendable templates render cleanly** to `$TMP/ocidm-email-module-preview/`
3. FastAPI compileall (`python -m compileall app/ alembic/ tests/`) — **exit 0**
4. Aggressive OSM-leak grep — 8 matches, **all documentation of EXCLUSIONS** in docstrings/README (e.g. "OOS templates dropped: invoice.html, estimate.html..."). Zero import dependencies (`from app.accounting`, `from app.contacts`, etc. all return clean).
5. README + INSTALL + SECURITY end-to-end coherence check — pass; **all 12 architectural rules present in SECURITY.md** in order
6. Test extraction parity — 8 test files + conftest + __init__ = 10 .py; **8/8 test files carry `# TODO consumer-bound` markers**
7. Fresh-clone smoke (`cp -r` to /tmp + cold read) — pass; 97 files present (96 tracked + render output dir entries)
8. Spec self-consistency re-check (placeholders.md ↔ templates) — **forward direction all 6 slugs clean**; backward direction has intentional catalog-supersets (admin-override surface area)

### Repo contents at 0.1.0
- `/spec/` — schema, 7 templates (+ subject.txt for each), 5 flow docs, brand/env catalogs, 4 Gherkin scenario files, verification gate
- `/reference-impl/fastapi/` — full FastAPI port (15 Python files), Alembic migrations, React/Vite frontend (5 components/pages), 8 test files
- `/examples/render-templates.mjs` — Node script for template-render smoke
- Governance: README, INSTALL, SECURITY (12 rules), LICENSE (MIT), CHANGELOG, .github/ISSUE_TEMPLATE/port-request.md
- **97 files tracked.**

### Tag
`v0.1.0` — created in the final push step (after `gh repo create` and the initial push so the tag carries the right commit hashes).
