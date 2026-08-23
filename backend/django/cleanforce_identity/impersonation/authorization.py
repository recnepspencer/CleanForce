"""Resolve and invoke the consumer-owned impersonation permission adapter."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from cleanforce_identity.contracts import (
    ImpersonationAuthorization,
    ImpersonationAuthorizationAdapter,
    ImpersonationAuthorizationRequest,
)

SETTING_NAME = "IDENTITY_IMPERSONATION_AUTHORIZER"


def resolve_impersonation_authorizer() -> ImpersonationAuthorizationAdapter | None:
    configured = getattr(settings, SETTING_NAME, "")
    if configured is None or configured == "":
        return None
    resolved = _resolve_configured_value(configured)
    try:
        adapter = resolved() if isinstance(resolved, type) else resolved
    except TypeError as exc:
        raise ImproperlyConfigured(
            f"{SETTING_NAME} must resolve to a zero-argument adapter"
        ) from exc
    if not callable(getattr(adapter, "authorize_impersonation", None)):
        raise ImproperlyConfigured(f"{SETTING_NAME} must implement authorize_impersonation()")
    return adapter


def authorize_impersonation(
    request: ImpersonationAuthorizationRequest,
) -> ImpersonationAuthorization:
    adapter = resolve_impersonation_authorizer()
    if adapter is None:
        return ImpersonationAuthorization(
            allowed=False,
            policy_id="cleanforce.impersonation.disabled",
        )
    result = adapter.authorize_impersonation(request)
    if not isinstance(result, ImpersonationAuthorization):
        raise ImproperlyConfigured(
            f"{SETTING_NAME}.authorize_impersonation() must return ImpersonationAuthorization"
        )
    return result


def _resolve_configured_value(configured: object) -> object:
    if not isinstance(configured, str):
        return configured
    try:
        return import_string(configured.strip())
    except (ImportError, AttributeError, TypeError, ValueError) as exc:
        raise ImproperlyConfigured(f"{SETTING_NAME} must resolve to an importable adapter") from exc


__all__ = ["authorize_impersonation", "resolve_impersonation_authorizer"]
