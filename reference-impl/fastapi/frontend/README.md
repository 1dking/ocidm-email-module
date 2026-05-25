# Frontend reference (React + Vite)

These are the React components extracted from OSM and adapted for the module reference. They're **patterns to copy**, not a runnable app.

## What each component assumes

All four components assume:

- An `api` client at `@/api/client` with `.get/.post/.put/.delete` methods returning `{ data: T }` shaped responses. The reference doesn't ship the client — replace with `fetch`, `axios`, `ky`, or your stack's preference.
- An auth store at `@/stores/authStore` exposing `{ user: { id, email, full_name } }`. Consumer projects replace with their own auth context / hook.
- A branding hook at `@/hooks/useBranding` returning `{ logoUrl, orgName }` (or equivalent). Replace with your project's brand source.
- `react-router` for `<Link>` and `useNavigate`. Substitute Next.js `next/link` + `useRouter`, TanStack Router, etc.
- `@tanstack/react-query` for server state. Substitute SWR, Apollo Client, raw fetch in `useEffect`, etc.
- `sonner` for toasts. Substitute any toast library.
- TailwindCSS classes for styling. Translate to your CSS solution; the layouts work without Tailwind.
- `lucide-react` for icons. Drop or swap freely.

## Component list

- `PasswordResetRequestPage.tsx` — `/auth/password-reset/request` form. Submits email; renders "if an account exists" message regardless of result (Rule 5).
- `PasswordResetConfirmPage.tsx` — `/auth/password-reset/confirm/:token` form. Submits token + new password; auto-logs-in on success.
- `SmtpSettings.tsx` — `/api/email/configs` CRUD UI. **Rule 12 applied**: test-send button has no recipient field; backend always sends to the authenticated user.
- `EmailTemplatesSettings.tsx` — `/api/email/templates` CRUD UI with reveal-system-default + clickable placeholder chips. **Rule 12 applied**: test-send has no recipient input.
- `AdminInvitePage.tsx` — `/api/admin/users` invite form. Shows `invite_link` from the response (Rule 11) regardless of email send status.

## Deviations from OSM source

- **Rule 12 fix in SmtpSettings.tsx + EmailTemplatesSettings.tsx**: OSM has UI inputs for the test-send recipient. Reference port removes them; recipient is server-controlled.
- **AdminInvitePage.tsx is fresh** (not extracted from OSM). OSM's `AdminTeamPage.tsx` is a team setup/tracking page, not an invite form. The actual invite endpoint exists (`POST /api/auth/users`) but OSM never built a dedicated React form for it. The reference ships one that exercises the Rule 11 invite-link surface.
- **Brand strings**: OSM-specific names ("Accountant", "O-Brain") replaced with `BRAND_PRODUCT_NAME` references via the branding hook.
- **Route paths**: OSM-specific destinations (`/brain`, `/dashboard`) replaced with `/` and `/login` generic defaults.

## What's NOT shipped

This directory does NOT contain:

- A root `App.tsx` or routing config — the components are designed to plug into your existing route tree.
- A Vite config — your build setup handles that. `package.json` lists the deps the components use.
- A working `index.html` — see your stack.
- Tests — frontend tests are consumer-bound (depend on the API client shape). Spec-level scenarios at [../../../spec/tests/scenarios/](../../../spec/tests/scenarios/) cover the contract without binding to any UI.

To use these in your project: copy the files, adapt the imports (`@/api/client` → your client, etc.), wire to your routes, replace Tailwind classes if needed.
