"""Shared HTTP client-error contracts for API and request capabilities."""

from __future__ import annotations

from ninja.errors import HttpError


class ApiClientError(HttpError):
    def __init__(
        self,
        status_code: int,
        message: str,
        code: str,
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(status_code, message)
        self.code = code
        self.detail = detail if detail is not None else message


class BadRequestError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "bad_request",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(400, message, code, detail=detail)


class ForbiddenError(ApiClientError):
    def __init__(
        self,
        message: str,
        code: str = "forbidden",
        *,
        detail: object | None = None,
    ) -> None:
        super().__init__(403, message, code, detail=detail)


__all__ = ["ApiClientError", "BadRequestError", "ForbiddenError"]
