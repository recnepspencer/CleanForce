from __future__ import annotations

from urllib.parse import urljoin, urlparse

from django.conf import settings


def resolve_approved_return_url(raw_value: str | None, *, fallback: str) -> str:
    safe_fallback = _resolve_safe_fallback(fallback)
    return _read_approved_return_url(raw_value, fallback=safe_fallback) or safe_fallback


def _read_approved_return_url(raw_value: str | None, *, fallback: str) -> str | None:
    if not raw_value:
        return None

    absolute_url = _normalize_return_url(raw_value, fallback=fallback)
    if absolute_url is None:
        return None

    parsed = urlparse(absolute_url)
    if not parsed.scheme and not parsed.netloc and parsed.path.startswith("/"):
        return absolute_url

    origin = _read_origin(absolute_url)
    if origin is None or origin not in settings.PLATFORM_ALLOWED_RETURN_ORIGINS:
        return None
    if not parsed.path.startswith("/"):
        return None
    return absolute_url


def _normalize_return_url(raw_value: str, *, fallback: str) -> str | None:
    if _contains_unsafe_url_characters(raw_value):
        return None

    relative_path = _read_safe_relative_path(raw_value)
    if relative_path is not None:
        fallback_origin = _read_origin(fallback)
        if fallback_origin is None:
            return None
        return urljoin(fallback_origin, relative_path)

    parsed = urlparse(raw_value)
    if not parsed.scheme or not parsed.netloc:
        return None
    return raw_value


def _read_origin(raw_url: str) -> str | None:
    parsed = urlparse(raw_url)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def _read_safe_relative_path(raw_path: str | None) -> str | None:
    if not raw_path or _contains_unsafe_url_characters(raw_path):
        return None
    parsed = urlparse(raw_path)
    if parsed.scheme or parsed.netloc:
        return None
    if not raw_path.startswith("/") or raw_path.startswith("//"):
        return None
    return raw_path


def _contains_unsafe_url_characters(raw_value: str) -> bool:
    return "\\" in raw_value or any(
        ord(character) < 0x20 or ord(character) == 0x7F for character in raw_value
    )


def _resolve_safe_fallback(raw_fallback: str | None) -> str:
    fallback = str(raw_fallback or "").strip()
    if _contains_unsafe_url_characters(fallback):
        return "/"
    relative_path = _read_safe_relative_path(fallback)
    if relative_path is not None:
        return relative_path

    parsed = urlparse(fallback)
    origin = _read_origin(fallback)
    if (
        origin is None
        or origin not in settings.PLATFORM_ALLOWED_RETURN_ORIGINS
        or not parsed.path.startswith("/")
    ):
        return "/"
    return fallback


__all__ = ["resolve_approved_return_url"]
