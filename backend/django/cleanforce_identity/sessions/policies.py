from __future__ import annotations

from django.http import HttpRequest

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.sessions.selectors import read_authenticated_session_state


def require_authenticated_session(request: HttpRequest) -> AuthenticatedSessionState:
    return read_authenticated_session_state(request)
