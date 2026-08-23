"""Framework-neutral errors for invalid platform declarations."""

from __future__ import annotations


class PlatformConfigurationError(Exception):
    status_code = 500

    def __init__(
        self,
        message: str,
        *,
        code: str = "platform_configuration_error",
        detail: object | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.detail = detail if detail is not None else message


class PlatformDeclarationError(PlatformConfigurationError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "platform_declaration_error",
        detail: object | None = None,
    ) -> None:
        super().__init__(message, code=code, detail=detail)


class PlatformRegistrationError(PlatformConfigurationError):
    def __init__(
        self,
        message: str,
        *,
        code: str = "platform_registration_error",
        detail: object | None = None,
    ) -> None:
        super().__init__(message, code=code, detail=detail)


__all__ = [
    "PlatformConfigurationError",
    "PlatformDeclarationError",
    "PlatformRegistrationError",
]
