"""Optional API-key authentication middleware.

The platform owns the request/session bridge, while the application owns API
key storage. Configure ``PLATFORM_API_KEY_RESOLVER`` with a callable accepting
the plain key and returning ``(subject, email, name)`` or ``None``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.utils.module_loading import import_string

from backend_platform.authorization.runtime.identity import (
    identity_is_present,
    write_api_key_identity,
)


class ApiKeyAuthenticationMiddleware:
    """Bridge an application API-key resolver into identity session claims."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if identity_is_present(request):
            return self.get_response(request)

        plain_key = _extract_plain_key(request.META.get("HTTP_AUTHORIZATION", ""))
        if plain_key is None:
            return self.get_response(request)

        identity = _resolve_api_key(plain_key)
        if identity is not None:
            write_api_key_identity(request, identity)

        return self.get_response(request)


def _extract_plain_key(auth_header: str) -> str | None:
    if auth_header.startswith("ApiKey "):
        candidate = auth_header[7:].strip()
        return candidate or None
    return auth_header.strip() if auth_header.startswith("ak_") else None


def _resolve_api_key(plain_key: str) -> tuple[str, str, str | None] | None:
    resolver_path = str(getattr(settings, "PLATFORM_API_KEY_RESOLVER", "") or "").strip()
    if not resolver_path:
        return None
    resolver = import_string(resolver_path)
    if not callable(resolver):
        raise TypeError("PLATFORM_API_KEY_RESOLVER must resolve to a callable")
    result: Any = resolver(plain_key)
    if result is None:
        return None
    if not isinstance(result, tuple) or len(result) != 3:
        raise TypeError("PLATFORM_API_KEY_RESOLVER must return (subject, email, name)")
    subject, email, name = result
    return str(subject), str(email), None if name is None else str(name)
