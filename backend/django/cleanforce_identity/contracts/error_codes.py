from __future__ import annotations

from enum import StrEnum


class IdentityErrorCode(StrEnum):
    AUTHENTICATION_REQUIRED = "authentication_required"
    INVALID_AUTHENTICATED_SESSION = "invalid_authenticated_session"
    INACTIVE_IDENTITY = "inactive_identity"
    INVALID_REAUTH_REQUEST = "invalid_reauth_request"
    REAUTH_CHALLENGE_NOT_FOUND = "reauth_challenge_not_found"
    REAUTH_PASSWORD_VERIFICATION_FAILED = "reauth_password_verification_failed"
    PASSWORD_RESET_UNAVAILABLE = "password_reset_unavailable"
    INVALID_PASSWORD = "invalid_password"
