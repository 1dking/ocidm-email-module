"""Pydantic schemas for SMTP config + email-related I/O.

Extracted from OSM email/schemas.py — dropped SendInvoiceEmailRequest
and SendReminderEmailRequest (OOS, stay in PORTABLE ACCOUNTING MODULE).
"""
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------------------------------------------------------------------------
# SMTP Config
# ---------------------------------------------------------------------------

class SmtpConfigCreate(BaseModel):
    name: str = Field(..., max_length=100)
    host: str = Field(..., max_length=255)
    port: int = Field(default=587, ge=1, le=65535)
    username: str = Field(..., max_length=255)
    password: str = Field(..., min_length=1, description="Plaintext password — encrypted before storage")
    from_email: EmailStr = Field(..., max_length=255)
    from_name: str = Field(..., max_length=255)
    use_tls: bool = True
    is_default: bool = False


class SmtpConfigUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    username: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, min_length=1)
    from_email: Optional[EmailStr] = Field(default=None, max_length=255)
    from_name: Optional[str] = Field(default=None, max_length=255)
    use_tls: Optional[bool] = None
    is_default: Optional[bool] = None


class SmtpConfigResponse(BaseModel):
    """API response shape. Note: password field is INTENTIONALLY ABSENT
    — never return the encrypted bytes, never return the plaintext.
    Admin UI shows a masked placeholder ('••••••••') from a client-side
    constant. See SECURITY.md Rule 8.
    """
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    host: str
    port: int
    username: str
    from_email: str
    from_name: str
    use_tls: bool
    is_default: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Test email — Rule 12: recipient is NEVER client-supplied. The endpoint
# ignores any body field and sends to request.user.email server-side.
# This schema accepts only the SMTP config to test.
# ---------------------------------------------------------------------------

class TestEmailRequest(BaseModel):
    smtp_config_id: uuid.UUID


# ---------------------------------------------------------------------------
# Password reset
# ---------------------------------------------------------------------------

class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8)


# ---------------------------------------------------------------------------
# Admin invite
# ---------------------------------------------------------------------------

class AdminInviteRequest(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    role: Optional[str] = "member"
    send_invite: bool = True
