from __future__ import annotations

from backend_platform.api import DomainClientError

from cleanforce_identity.contracts.error_codes import IdentityErrorCode


class AuthenticationClientError(DomainClientError):
    def __init__(self, status_code: int, message: str, code: IdentityErrorCode) -> None:
        super().__init__(status_code, message, str(code))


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
