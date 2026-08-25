from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect

from cleanforce_identity.authentication.services.redirects import (
    resolve_approved_return_url,
)
from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.sessions.facade import (
    persist_authenticated_session as persist_session_state,
)

POST_AUTH_REDIRECT_SESSION_KEY = "identity.post_auth_redirect"


def persist_authenticated_session(
    request: HttpRequest,
    session_state: AuthenticatedSessionState,
) -> None:
    persist_session_state(request, session_state)


def build_post_login_redirect(request: HttpRequest) -> HttpResponse:
    return redirect(_consume_post_auth_redirect(request))


def perform_local_logout(request: HttpRequest) -> HttpResponse:
    requested_redirect = resolve_approved_return_url(
        _read_requested_redirect_value(request),
        fallback=settings.PLATFORM_DEFAULT_RETURN_URL,
    )
    request.session.flush()
    return redirect(requested_redirect)


def _read_requested_redirect_value(request: HttpRequest) -> str | None:
    return (
        request.GET.get("return_to")
        or request.GET.get("next")
        or request.session.get(POST_AUTH_REDIRECT_SESSION_KEY)
    )


def _consume_post_auth_redirect(request: HttpRequest) -> str:
    return resolve_approved_return_url(
        request.session.pop(POST_AUTH_REDIRECT_SESSION_KEY, None),
        fallback=settings.PLATFORM_DEFAULT_RETURN_URL,
    )
