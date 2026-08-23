from __future__ import annotations

from backend_platform.api import DomainClientError

from cleanforce_identity.contracts.error_codes import IdentityErrorCode


class UsersClientError(DomainClientError):
    def __init__(self, status_code: int, message: str, code: IdentityErrorCode) -> None:
        super().__init__(status_code, message, str(code))


class InactiveIdentityRecordError(UsersClientError):
    def __init__(self) -> None:
        super().__init__(403, "Inactive user", IdentityErrorCode.INACTIVE_IDENTITY)


class IdentityEmailConflict(LookupError):
    def __init__(self) -> None:
        super().__init__("Email already registered")


class IdentityUserNotFound(LookupError):
    def __init__(self) -> None:
        super().__init__("User not found")


class IdentityProfilePhotoNotFound(LookupError):
    def __init__(self) -> None:
        super().__init__("Profile photo not found")


__all__ = [
    "IdentityEmailConflict",
    "IdentityProfilePhotoNotFound",
    "IdentityUserNotFound",
    "InactiveIdentityRecordError",
    "UsersClientError",
]
