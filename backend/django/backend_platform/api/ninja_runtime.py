"""Create and configure the Django Ninja runtime owned by the API package."""

from __future__ import annotations

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from ninja import NinjaAPI
from ninja.errors import HttpError, ValidationError

from backend_platform.api.constants import (
    API_ERROR_CODE_BAD_REQUEST,
    API_ERROR_CODE_HTTP_ERROR,
    API_ERROR_CODE_NOT_FOUND,
    API_ERROR_CODE_VALIDATION_ERROR,
    API_ERROR_DETAIL_BAD_REQUEST,
    API_ERROR_DETAIL_INTERNAL_SERVER_ERROR,
    API_ERROR_DETAIL_NOT_FOUND,
)
from backend_platform.api.errors import ApiClientError, PlatformConfigurationError
from backend_platform.api.routing import install_route_graph_compiler
from backend_platform.request_diagnostics import validation_error_response
from backend_platform.requests.errors import RequestValidationError


def create_api(*, title: str, version: str) -> NinjaAPI:
    api = NinjaAPI(title=title, version=version)
    api.add_exception_handler(Http404, _handle_http_404)
    api.add_exception_handler(ApiClientError, _handle_client_error)
    api.add_exception_handler(PlatformConfigurationError, _handle_platform_configuration_error)
    api.add_exception_handler(HttpError, _handle_http_error)
    api.add_exception_handler(ValidationError, validation_error_response)
    return install_route_graph_compiler(api)


def _handle_platform_configuration_error(
    request: HttpRequest,
    exc: PlatformConfigurationError | type[PlatformConfigurationError],
) -> HttpResponse:
    if isinstance(exc, type):
        return _api_response(
            request,
            status=500,
            detail=API_ERROR_DETAIL_INTERNAL_SERVER_ERROR,
            code=API_ERROR_CODE_HTTP_ERROR,
        )
    return _api_response(request, status=exc.status_code, detail=exc.detail, code=exc.code)


def _handle_http_404(request: HttpRequest, exc: Http404 | type[Http404]) -> HttpResponse:
    message = API_ERROR_DETAIL_NOT_FOUND
    if settings.DEBUG and not isinstance(exc, type) and str(exc):
        message = str(exc)
    return _api_response(request, status=404, detail=message, code=API_ERROR_CODE_NOT_FOUND)


def _handle_client_error(
    request: HttpRequest,
    exc: ApiClientError | type[ApiClientError],
) -> HttpResponse:
    if isinstance(exc, type):
        return _api_response(
            request,
            status=400,
            detail=API_ERROR_DETAIL_BAD_REQUEST,
            code=API_ERROR_CODE_BAD_REQUEST,
        )
    detail: object = exc.detail
    if isinstance(exc, RequestValidationError) and exc.errors:
        detail = list(exc.errors)
    return _api_response(request, status=exc.status_code, detail=detail, code=exc.code)


def _handle_http_error(request: HttpRequest, exc: HttpError | type[HttpError]) -> HttpResponse:
    if isinstance(exc, type):
        return _api_response(
            request,
            status=500,
            detail=API_ERROR_DETAIL_INTERNAL_SERVER_ERROR,
            code=API_ERROR_CODE_HTTP_ERROR,
        )
    code = getattr(exc, "code", _default_http_error_code(exc.status_code))
    detail = _http_error_detail(exc)
    return _api_response(request, status=exc.status_code, detail=detail, code=code)


def _http_error_detail(exc: HttpError) -> object:
    """Read structured errors without invoking Ninja's string conversion."""

    if hasattr(exc, "detail"):
        return exc.detail
    message = getattr(exc, "message", None)
    if message is not None:
        return message
    return API_ERROR_DETAIL_INTERNAL_SERVER_ERROR


def _api_response(
    request: HttpRequest,
    *,
    status: int,
    detail: object,
    code: str,
) -> HttpResponse:
    return JsonResponse({"detail": detail, "code": code}, status=status)


def _default_http_error_code(status_code: int) -> str:
    if status_code == 400:
        return API_ERROR_CODE_BAD_REQUEST
    if status_code == 404:
        return API_ERROR_CODE_NOT_FOUND
    if status_code == 422:
        return API_ERROR_CODE_VALIDATION_ERROR
    return API_ERROR_CODE_HTTP_ERROR


__all__ = ["create_api"]
