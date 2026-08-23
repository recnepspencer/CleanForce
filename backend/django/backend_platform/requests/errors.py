from __future__ import annotations

from backend_platform.requests.client_errors import BadRequestError, ForbiddenError


class RequestBindingError(BadRequestError):
    def __init__(self, message: str, code: str = "request_binding_error") -> None:
        super().__init__(message, code)


class RequestValidationError(BadRequestError):
    def __init__(
        self,
        message: str = "Request validation failed",
        *,
        errors: tuple[dict[str, object], ...] = (),
    ) -> None:
        super().__init__(message, code="request_validation_failed", detail=errors or message)
        self.errors = errors


class RequestAuthorizationError(ForbiddenError):
    def __init__(self, message: str = "Request authorization failed") -> None:
        super().__init__(message, code="request_authorization_failed")


__all__ = [
    "RequestAuthorizationError",
    "RequestBindingError",
    "RequestValidationError",
]
