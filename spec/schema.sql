-- OCIDM Email Module — canonical schema
-- Postgres-flavored DDL. SQLite consumers translate at install time.
--
-- 3 required tables (v0.1.0):
--   smtp_configs              — per-user SMTP credentials
--   email_template_overrides  — per-user template customization
--   password_reset_tokens     — single-use, time-bound reset tokens
--
-- 2 optional tables (commented out — opt in per consumer choice):
--   email_send_log            — DB-backed send audit (see flows/send-pipeline.md)
--   notification_events       — event-slug → template-slug registry (see flows/notification-channel.md)
--
-- Required FK target from consumer schema: users(id) UUID. The module
-- does not define users — consumer projects own that table.

-- ============================================================================
-- 1. smtp_configs
-- ============================================================================
-- Per-user SMTP credentials. Password is Fernet-encrypted (or AES-256-GCM
-- equivalent) at rest; the encryption key lives in ENCRYPTION_KEY env var.
-- API responses MUST mask the encrypted_password column (Rule 8).
--
-- is_default: when a user has multiple configs, the one with is_default=true
-- wins. The smtp_resolver falls back to system-default env vars when no
-- per-user config exists.

CREATE TABLE smtp_configs (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(100) NOT NULL,
    host                VARCHAR(255) NOT NULL,
    port                INTEGER      NOT NULL DEFAULT 587,
    username            VARCHAR(255) NOT NULL,
    encrypted_password  TEXT         NOT NULL,
    from_email          VARCHAR(255) NOT NULL,
    from_name           VARCHAR(255) NOT NULL,
    use_tls             BOOLEAN      NOT NULL DEFAULT TRUE,
    is_default          BOOLEAN      NOT NULL DEFAULT FALSE,
    created_by          UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_smtp_configs_created_by ON smtp_configs (created_by);
CREATE INDEX idx_smtp_configs_default    ON smtp_configs (created_by, is_default) WHERE is_default = TRUE;


-- ============================================================================
-- 2. email_template_overrides
-- ============================================================================
-- Per-user override of a system template's subject + body. body_override uses
-- {placeholder} string substitution ONLY (Rule 1) — never Jinja2. The list of
-- permitted placeholders per template_key lives in spec/placeholders.md.
-- The renderer validates against that list before substitution.
--
-- UNIQUE (user_id, template_key) — one override per user per template.

CREATE TABLE email_template_overrides (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    template_key        VARCHAR(50)  NOT NULL,
    subject_override    VARCHAR(255),
    body_override       TEXT,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, template_key)
);

CREATE INDEX idx_email_template_overrides_user ON email_template_overrides (user_id);


-- ============================================================================
-- 3. password_reset_tokens
-- ============================================================================
-- Single-use, time-bound password reset tokens (Rule 4). The token COLUMN
-- stores the SHA-256 HASH of the token sent in the email (Rule 9). The
-- plaintext token never reaches the database.
--
-- NOTE for consumers porting from OSM: OSM v1 stores plaintext tokens in
-- this column. This spec MANDATES hashing. The FastAPI reference port at
-- ../reference-impl/fastapi/ fixes this during extraction. See
-- flows/password-reset.md for the implementation pattern.

CREATE TABLE password_reset_tokens (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash          VARCHAR(128) NOT NULL UNIQUE,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ  NOT NULL,
    used_at             TIMESTAMPTZ
);

CREATE INDEX idx_password_reset_tokens_hash ON password_reset_tokens (token_hash);
CREATE INDEX idx_password_reset_tokens_user_active
    ON password_reset_tokens (user_id, created_at) WHERE used_at IS NULL;


-- ============================================================================
-- OPTIONAL: email_send_log (defer to v1.1 OR enable now per consumer choice)
-- ============================================================================
-- DB-backed audit trail of every send attempt. v0.1.0 ships with structured
-- app-level logging as the substitute (faster, no schema cost, sufficient
-- for forensic reconstruction). Enable this table if you need queryable
-- audit reads (admin "show me all sends to user X in the last 7 days").
--
-- See flows/send-pipeline.md for the write-site discussion.
--
-- CREATE TABLE email_send_log (
--     id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
--     user_id          UUID         REFERENCES users(id) ON DELETE SET NULL,
--     recipient_email  VARCHAR(255) NOT NULL,
--     template_key     VARCHAR(50)  NOT NULL,
--     subject          VARCHAR(255) NOT NULL,
--     status           VARCHAR(20)  NOT NULL CHECK (status IN ('queued','sent','failed')),
--     error_message    TEXT,
--     smtp_config_id   UUID         REFERENCES smtp_configs(id) ON DELETE SET NULL,
--     sent_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
-- );
-- CREATE INDEX idx_email_send_log_user_sent ON email_send_log (user_id, sent_at DESC);
-- CREATE INDEX idx_email_send_log_recipient ON email_send_log (recipient_email);


-- ============================================================================
-- OPTIONAL: notification_events (registry pattern — alternative to code handlers)
-- ============================================================================
-- Event slug → template slug registry. Lets non-engineers add new
-- notification types without code changes. The alternative pattern (code
-- handlers in a dispatcher) is equally valid and simpler at small scale.
-- See flows/notification-channel.md for the trade-offs.
--
-- CREATE TABLE notification_events (
--     id                    UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
--     event_slug            VARCHAR(50)  NOT NULL UNIQUE,
--     default_template_slug VARCHAR(50)  NOT NULL,
--     is_active             BOOLEAN      NOT NULL DEFAULT TRUE,
--     created_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW()
-- );
-- INSERT INTO notification_events (event_slug, default_template_slug) VALUES
--     ('user.registered',        'welcome'),
--     ('user.password_changed',  'password_changed'),
--     ('user.invited',           'admin_invite');


-- ============================================================================
-- RLS (Row-Level Security) — REQUIRED per SECURITY.md companion rules
-- ============================================================================
-- Enable RLS on every user-data table. Below are the policy patterns; adjust
-- the identifier of the "current authenticated user" to match your auth setup
-- (Supabase: auth.uid(); Hasura: current_setting('hasura.user.id'); etc).

-- ALTER TABLE smtp_configs ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY smtp_configs_user_isolation ON smtp_configs
--     USING (created_by = auth.uid())
--     WITH CHECK (created_by = auth.uid());

-- ALTER TABLE email_template_overrides ENABLE ROW LEVEL SECURITY;
-- CREATE POLICY email_template_overrides_user_isolation ON email_template_overrides
--     USING (user_id = auth.uid())
--     WITH CHECK (user_id = auth.uid());

-- ALTER TABLE password_reset_tokens ENABLE ROW LEVEL SECURITY;
-- -- Reset tokens are only read by the unauthenticated /confirm endpoint via
-- -- service-role (admin) client. App-level access (admin debugging) should
-- -- not bypass this — keep tokens locked down even for ops.
-- CREATE POLICY password_reset_tokens_service_role_only ON password_reset_tokens
--     USING (FALSE);
