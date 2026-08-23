from __future__ import annotations

from enum import StrEnum


class IdentityErrorCode(StrEnum):
    AUTHENTICATION_REQUIRED = "authentication_required"
    INVALID_AUTHENTICATED_SESSION = "invalid_authenticated_session"
    INACTIVE_IDENTITY = "inactive_identity"
    INVALID_REAUTH_REQUEST = "invalid_reauth_request"
    REAUTH_CHALLENGE_NOT_FOUND = "reauth_challenge_not_found"
    REAUTH_PASSWORD_VERIFICATION_FAILED = "reauth_password_verification_failed"
    MISSING_SAML_SUBJECT = "missing_saml_subject"
    MISSING_SAML_EMAIL_ATTRIBUTE = "missing_saml_email_attribute"
    SAML_LOGIN_START_FAILED = "saml_login_start_failed"
    INVALID_SAML_RESPONSE = "invalid_saml_response"
    SAML_AUTHENTICATION_INCOMPLETE = "saml_authentication_incomplete"
    SAML_METADATA_BUILD_FAILED = "saml_metadata_build_failed"
    PASSWORD_RESET_UNAVAILABLE = "password_reset_unavailable"
    INVALID_PASSWORD = "invalid_password"
    IDENTITY_PROVIDER_DISABLED = "identity_provider_disabled"
    IDENTITY_PROVIDER_CONFIGURATION_INVALID = "identity_provider_configuration_invalid"
