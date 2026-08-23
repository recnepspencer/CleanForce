from __future__ import annotations

from backend_platform.api import DomainClientError

from cleanforce_identity.contracts.error_codes import IdentityErrorCode


class SessionClientError(DomainClientError):
    def __init__(self, status_code: int, message: str, code: IdentityErrorCode) -> None:
        super().__init__(status_code, message, str(code))


class IdentityAuthenticationRequiredError(SessionClientError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(401, message, IdentityErrorCode.AUTHENTICATION_REQUIRED)


class InvalidAuthenticatedSessionError(SessionClientError):
    def __init__(self, message: str) -> None:
        super().__init__(401, message, IdentityErrorCode.INVALID_AUTHENTICATED_SESSION)
