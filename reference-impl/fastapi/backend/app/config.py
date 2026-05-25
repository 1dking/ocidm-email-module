"""Settings loader — env vars per spec/env-vars.md.

Pydantic-settings shape, but reference-only; consumer projects almost
always have their own Settings class. The module's services accept a
Settings instance via dependency injection so consumers can swap their
own.
"""
import os
from dataclasses import dataclass


@dataclass
class Settings:
    # SMTP
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_use_tls: bool = True
    smtp_from_name: str = "OCIDM"
    smtp_from_email: str = ""

    # Encryption
    encryption_key: str = ""

    # Password reset
    password_reset_token_ttl_hours: int = 1
    password_reset_rate_limit_per_hour: int = 3

    # App
    public_base_url: str = "http://localhost:8000"
    app_base_url: str = "http://localhost:8000"
    invite_token_ttl_hours: int = 72

    # Auth (consumer-bound — module assumes JWT or similar; defaults are
    # placeholders that consumer projects override)
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30

    # Brand (consumer overrides per deployment — see spec/brand-variables.md)
    brand_product_name: str = "OCIDM"
    brand_logo_url: str = ""
    brand_primary_color: str = "#1A1A2E"
    brand_accent_color: str = "#E94560"
    brand_support_email: str = "support@ocidm.io"
    brand_domain: str = "ocidm.io"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            smtp_host=os.getenv("SMTP_HOST", ""),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_pass=os.getenv("SMTP_PASS", ""),
            smtp_use_tls=os.getenv("SMTP_USE_TLS", "true").lower() == "true",
            smtp_from_name=os.getenv("SMTP_FROM_NAME", "OCIDM"),
            smtp_from_email=os.getenv("SMTP_FROM_EMAIL", ""),
            encryption_key=os.getenv("ENCRYPTION_KEY", ""),
            password_reset_token_ttl_hours=int(os.getenv("PASSWORD_RESET_TOKEN_TTL_HOURS", "1")),
            password_reset_rate_limit_per_hour=int(os.getenv("PASSWORD_RESET_RATE_LIMIT_PER_HOUR", "3")),
            public_base_url=os.getenv("APP_BASE_URL", "http://localhost:8000"),
            app_base_url=os.getenv("APP_BASE_URL", "http://localhost:8000"),
            invite_token_ttl_hours=int(os.getenv("INVITE_TOKEN_TTL_HOURS", "72")),
            secret_key=os.getenv("SECRET_KEY", "change-me-in-production"),
            brand_product_name=os.getenv("BRAND_PRODUCT_NAME", "OCIDM"),
            brand_logo_url=os.getenv("BRAND_LOGO_URL", ""),
            brand_primary_color=os.getenv("BRAND_PRIMARY_COLOR", "#1A1A2E"),
            brand_accent_color=os.getenv("BRAND_ACCENT_COLOR", "#E94560"),
            brand_support_email=os.getenv("BRAND_SUPPORT_EMAIL", "support@ocidm.io"),
            brand_domain=os.getenv("BRAND_DOMAIN", "ocidm.io"),
        )
