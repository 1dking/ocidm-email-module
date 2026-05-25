/**
 * render-templates.mjs — one-off Jinja2-flavored template smoke.
 *
 * Loads every spec/templates/*.html, substitutes sample BRAND_* values
 * + sample placeholders from spec/placeholders.md, writes the rendered
 * output to /tmp/email-preview-<slug>.html for browser eye-check.
 *
 * This is NOT a full Jinja2 implementation. It handles the subset our
 * spec templates actually use:
 *   - {{ brand_var | default("X") }}             value or default
 *   - {{ brand_var | default(other | default("X")) }}  nested default
 *   - {{ var }}                                   value or empty
 *   - {% extends "base_layout.html" %}            nest into base
 *   - {% block content %} ... {% endblock %}      inject content block
 *   - {% if x %} ... {% endif %}                  conditional (truthy)
 *   - {placeholder}                               admin-override sub
 *
 * If your spec adds new Jinja2 features later, extend the substitution
 * helpers below. The full renderer at reference-impl/fastapi/backend/
 * app/email/renderer.py uses real Jinja2.
 *
 * Run: node examples/render-templates.mjs
 */
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { tmpdir } from 'node:os'

const __dirname = dirname(fileURLToPath(import.meta.url))
const SPEC_TEMPLATES = join(__dirname, '..', 'spec', 'templates')
const OUT_DIR = join(tmpdir(), 'ocidm-email-module-preview')

if (!existsSync(OUT_DIR)) mkdirSync(OUT_DIR, { recursive: true })

const brand = {
  brand_product_name: 'OCIDM',
  brand_product_tagline: 'AI Business OS',
  brand_logo_url: 'https://example.com/logo.png',
  brand_primary_color: '#1A1A2E',
  brand_accent_color: '#E94560',
  brand_text_color: '#0F172A',
  brand_bg_color: '#FFFFFF',
  brand_button_bg: '#E94560',
  brand_button_text: '#FFFFFF',
  brand_domain: 'ocidm.io',
  brand_support_email: 'support@ocidm.io',
  brand_footer_address: '123 Example St, Toronto, ON M5V 0J1, Canada',
  brand_unsubscribe_url_base: 'https://app.ocidm.io/unsubscribe',
  year: 2026,
}

const samples = {
  welcome: {
    user_name: 'Alice',
    user_email: 'alice@example.com',
    product_name: brand.brand_product_name,
    login_url: 'https://app.example.com/login',
    onboarding_url: 'https://app.example.com/dashboard',
    support_email: brand.brand_support_email,
  },
  password_reset: {
    user_name: 'Alice',
    reset_url: 'https://app.example.com/auth/password-reset/confirm/abc123',
    expires_in: '1 hour',
    product_name: brand.brand_product_name,
    support_email: brand.brand_support_email,
  },
  admin_invite: {
    invitee_name: 'Alice',
    inviter_name: 'Admin User',
    organization_name: 'Example Org',
    invite_url: 'https://app.example.com/invite/xyz789',
    product_name: brand.brand_product_name,
    support_email: brand.brand_support_email,
  },
  password_changed: {
    user_name: 'Alice',
    changed_at: '2026-05-25 18:32 UTC',
    product_name: brand.brand_product_name,
    support_email: brand.brand_support_email,
  },
  generic_notification: {
    user_name: 'Alice',
    event_title: 'New comment on your post',
    event_body: "Sarah said: 'Can we move our 3pm to Thursday?'",
    action_url: 'https://app.example.com/comments/123',
    action_label: 'View comment',
    type_label: 'comment mentions',
    product_name: brand.brand_product_name,
    preferences_url: 'https://app.example.com/settings/notifications',
  },
  test_email: {
    product_name: brand.brand_product_name,
  },
}

function applyJinjaSubs(text, ctx) {
  // {{ var | default(other | default("X")) }} nested-default first
  text = text.replace(
    /\{\{\s*(\w+)\s*\|\s*default\s*\(\s*(\w+)\s*\|\s*default\s*\(\s*['"]([^'"]*)['"]\s*\)\s*\)\s*\}\}/g,
    (_, k1, k2, def) =>
      ctx[k1] !== undefined ? ctx[k1] : ctx[k2] !== undefined ? ctx[k2] : def,
  )
  // {{ var | default("X") }}
  text = text.replace(
    /\{\{\s*(\w+)\s*\|\s*default\s*\(\s*['"]([^'"]*)['"]\s*\)\s*\}\}/g,
    (_, key, def) => (ctx[key] !== undefined ? ctx[key] : def),
  )
  // {{ var }}
  text = text.replace(/\{\{\s*(\w+)\s*\}\}/g, (_, key) =>
    ctx[key] !== undefined ? ctx[key] : '',
  )
  // {% if x %} ... {% endif %}
  text = text.replace(
    /\{%\s*if\s+(\w+)\s*%\}([\s\S]*?)\{%\s*endif\s*%\}/g,
    (_, key, body) => (ctx[key] ? body : ''),
  )
  return text
}

function applyPlaceholderSubs(text, sample) {
  return text.replace(/\{(\w+)\}/g, (m, key) =>
    sample[key] !== undefined ? String(sample[key]) : m,
  )
}

function resolveTemplate(slug, baseLayout, ctx, sample) {
  let body = readFileSync(join(SPEC_TEMPLATES, `${slug}.html`), 'utf-8')

  const extendsMatch = body.match(/\{%\s*extends\s+['"]([^'"]+)['"]\s*%\}/)
  const blockMatch = body.match(
    /\{%\s*block\s+content\s*%\}([\s\S]*?)\{%\s*endblock\s*%\}/,
  )
  if (extendsMatch && blockMatch) {
    const blockContent = blockMatch[1]
    body = baseLayout.replace(
      /\{%\s*block\s+content\s*%\}[\s\S]*?\{%\s*endblock\s*%\}/,
      blockContent,
    )
  }

  body = applyJinjaSubs(body, ctx)
  body = applyPlaceholderSubs(body, sample)
  return body
}

const baseLayout = readFileSync(join(SPEC_TEMPLATES, 'base_layout.html'), 'utf-8')
const slugs = Object.keys(samples)

let rendered = 0
const errors = []

for (const slug of slugs) {
  try {
    const ctx = { ...brand, ...samples[slug] }
    const out = resolveTemplate(slug, baseLayout, ctx, samples[slug])
    const outPath = join(OUT_DIR, `email-preview-${slug}.html`)
    writeFileSync(outPath, out, 'utf-8')

    const leftoverJinja = (out.match(/\{\{[^}]+\}\}|\{%[^%]+%\}/g) || []).length
    if (leftoverJinja > 0) {
      errors.push(`${slug}: ${leftoverJinja} leftover Jinja2 token(s)`)
    } else {
      rendered++
    }
  } catch (e) {
    errors.push(`${slug}: ${e.message}`)
  }
}

console.log(`Rendered ${rendered}/${slugs.length} templates to ${OUT_DIR}`)
if (errors.length) {
  console.log('Errors:')
  for (const err of errors) console.log(`  - ${err}`)
  process.exit(1)
}
process.exit(0)
