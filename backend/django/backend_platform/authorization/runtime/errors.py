from __future__ import annotations

from ninja.errors import HttpError


class AuthorizationRailError(HttpError):
    def __init__(self, status_code: int, message: str, code: str) -> None:
        super().__init__(status_code, message)
        self.code = code


class AuthenticationRequiredError(AuthorizationRailError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(401, message, "authentication_required")


class InactiveIdentityError(AuthorizationRailError):
    def __init__(self) -> None:
        super().__init__(403, "Inactive user", "inactive_identity")
