from __future__ import annotations

from backend_platform.api.constants import API_ERROR_CODE_BAD_REQUEST, API_ERROR_CODE_NOT_FOUND
from backend_platform.declaration_errors import (
    PlatformConfigurationError,
    PlatformDeclarationError,
    PlatformRegistrationError,
)
from backend_platform.requests.client_errors import (
    ApiClientError,
    BadRequestError,
    ForbiddenError,
)


class DomainClientError(ApiClientError):
    def __init__(
        self,
        status_code: int,
        message: str,
        code: str,
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(status_code, message, code, detail=detail)


class UnauthorizedError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "unauthorized",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(401, message, code, detail=detail)


class NotFoundError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = API_ERROR_CODE_NOT_FOUND,
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(404, message, code, detail=detail)


class ConflictError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "conflict",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(409, message, code, detail=detail)


class PreconditionFailedError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "precondition_failed",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(412, message, code, detail=detail)


class DomainInvariantError(DomainClientError):
    def __init__(
        self,
        message: str,
        code: str = "domain_invariant_failed",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(422, message, code, detail=detail)


class ServiceUnavailableError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "service_unavailable",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(503, message, code, detail=detail)


def bad_request(
    message: str,
    *,
    code: str = API_ERROR_CODE_BAD_REQUEST,
    detail: object | None = None,
) -> BadRequestError:
    return BadRequestError(message, code=code, detail=detail)


def unauthorized(
    message: str,
    *,
    code: str = "unauthorized",
    detail: object | None = None,
) -> UnauthorizedError:
    return UnauthorizedError(message, code=code, detail=detail)


def forbidden(
    message: str,
    *,
    code: str = "forbidden",
    detail: object | None = None,
) -> ForbiddenError:
    return ForbiddenError(message, code=code, detail=detail)


def not_found(
    message: str,
    *,
    code: str = API_ERROR_CODE_NOT_FOUND,
    detail: object | None = None,
) -> NotFoundError:
    return NotFoundError(message, code=code, detail=detail)


def conflict(
    message: str,
    *,
    code: str = "conflict",
    detail: object | None = None,
) -> ConflictError:
    return ConflictError(message, code=code, detail=detail)


def precondition_failed(
    message: str,
    *,
    code: str = "precondition_failed",
    detail: object | None = None,
) -> PreconditionFailedError:
    return PreconditionFailedError(message, code=code, detail=detail)


def invariant_error(
    message: str,
    *,
    code: str = "domain_invariant_failed",
    detail: object | None = None,
) -> DomainInvariantError:
    return DomainInvariantError(message, code=code, detail=detail)


def service_unavailable(
    message: str,
    *,
    code: str = "service_unavailable",
    detail: object | None = None,
) -> ServiceUnavailableError:
    return ServiceUnavailableError(message, code=code, detail=detail)


__all__ = [
    "ApiClientError",
    "BadRequestError",
    "ConflictError",
    "DomainClientError",
    "DomainInvariantError",
    "ForbiddenError",
    "NotFoundError",
    "PlatformConfigurationError",
    "PlatformDeclarationError",
    "PlatformRegistrationError",
    "PreconditionFailedError",
    "ServiceUnavailableError",
    "UnauthorizedError",
    "bad_request",
    "conflict",
    "forbidden",
    "invariant_error",
    "not_found",
    "precondition_failed",
    "service_unavailable",
    "unauthorized",
]
