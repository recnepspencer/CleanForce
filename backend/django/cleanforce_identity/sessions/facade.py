from __future__ import annotations

from typing import Any

from django.http import HttpRequest

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.sessions.errors import IdentityAuthenticationRequiredError
from cleanforce_identity.sessions.policies import require_authenticated_session
from cleanforce_identity.sessions.services import (
    build_authenticated_session_payload,
    persist_authenticated_request_session,
)


def read_authenticated_session_state(
    request: HttpRequest,
) -> AuthenticatedSessionState:
    return require_authenticated_session(request)


def read_authenticated_session_payload(
    session_state: AuthenticatedSessionState,
) -> dict[str, Any]:
    return build_authenticated_session_payload(session_state)


def persist_authenticated_session(
    request: HttpRequest,
    session_state: AuthenticatedSessionState,
) -> None:
    persist_authenticated_request_session(request, session_state)


__all__ = [
    "IdentityAuthenticationRequiredError",
    "persist_authenticated_session",
    "read_authenticated_session_payload",
    "read_authenticated_session_state",
]
