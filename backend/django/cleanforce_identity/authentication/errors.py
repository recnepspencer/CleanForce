from __future__ import annotations

from backend_platform.api import DomainClientError

from cleanforce_identity.contracts.error_codes import IdentityErrorCode


class AuthenticationClientError(DomainClientError):
    def __init__(self, status_code: int, message: str, code: IdentityErrorCode) -> None:
        super().__init__(status_code, message, str(code))


class MissingSamlSubjectError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(401, "Missing SAML subject", IdentityErrorCode.MISSING_SAML_SUBJECT)


class MissingSamlEmailAttributeError(AuthenticationClientError):
    def __init__(self, attribute_name: str) -> None:
        super().__init__(
            401,
            f"Missing SAML email attribute: {attribute_name}",
            IdentityErrorCode.MISSING_SAML_EMAIL_ATTRIBUTE,
        )


class SamlLoginStartError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(
            500, "Unable to start SAML login", IdentityErrorCode.SAML_LOGIN_START_FAILED
        )


class InvalidSamlResponseError(AuthenticationClientError):
    def __init__(self, detail: str) -> None:
        super().__init__(
            401, f"Invalid SAML response: {detail}", IdentityErrorCode.INVALID_SAML_RESPONSE
        )


class SamlAuthenticationIncompleteError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(
            401,
            "SAML authentication did not complete",
            IdentityErrorCode.SAML_AUTHENTICATION_INCOMPLETE,
        )


class SamlMetadataBuildError(AuthenticationClientError):
    def __init__(self, detail: str) -> None:
        super().__init__(
            500,
            f"Unable to build SAML metadata: {detail}",
            IdentityErrorCode.SAML_METADATA_BUILD_FAILED,
        )


class PasswordResetUnavailableError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(
            503,
            "Password reset is currently unavailable",
            IdentityErrorCode.PASSWORD_RESET_UNAVAILABLE,
        )


class InvalidPasswordError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(401, "Invalid email or password", IdentityErrorCode.INVALID_PASSWORD)


class IdentityProviderDisabledError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(
            503,
            "External identity provider authentication is disabled",
            IdentityErrorCode.IDENTITY_PROVIDER_DISABLED,
        )


class IdentityProviderConfigurationError(AuthenticationClientError):
    def __init__(self, message: str) -> None:
        super().__init__(
            500,
            message,
            IdentityErrorCode.IDENTITY_PROVIDER_CONFIGURATION_INVALID,
        )


class ReauthChallengeNotFoundError(AuthenticationClientError):
    def __init__(self) -> None:
        super().__init__(
            404,
            "Reauthentication challenge not found",
            IdentityErrorCode.REAUTH_CHALLENGE_NOT_FOUND,
        )


class InvalidReauthRequestError(AuthenticationClientError):
    def __init__(self, message: str) -> None:
        super().__init__(400, message, IdentityErrorCode.INVALID_REAUTH_REQUEST)


class ReauthPasswordVerificationError(AuthenticationClientError):
    def __init__(self, message: str) -> None:
        super().__init__(
            400,
            message,
            IdentityErrorCode.REAUTH_PASSWORD_VERIFICATION_FAILED,
        )
