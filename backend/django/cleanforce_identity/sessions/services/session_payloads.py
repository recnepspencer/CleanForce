from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils import timezone

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.sessions.session_keys import (
    IDENTITY_CLAIMS_SESSION_KEY,
    IDENTITY_EMAIL_SESSION_KEY,
    IDENTITY_NAME_SESSION_KEY,
    IDENTITY_SUBJECT_SESSION_KEY,
)

_LAST_LOGIN_LOGGER = logging.getLogger("identity.session.last_login")


def build_authenticated_session_payload(
    session_state: AuthenticatedSessionState,
) -> dict[str, Any]:
    return {
        IDENTITY_SUBJECT_SESSION_KEY: session_state.claims.sub,
        IDENTITY_EMAIL_SESSION_KEY: session_state.claims.email,
        IDENTITY_NAME_SESSION_KEY: session_state.claims.name,
        IDENTITY_CLAIMS_SESSION_KEY: session_state.claims.model_dump(mode="json"),
    }


def persist_authenticated_request_session(
    request: HttpRequest,
    session_state: AuthenticatedSessionState,
) -> None:
    # Rotate any pre-authentication session before it receives authenticated
    # claims. This preserves the staged session data while closing fixation.
    request.session.cycle_key()
    for key, value in build_authenticated_session_payload(session_state).items():
        request.session[key] = value
    # Absolute expiry so the 12-hour lifetime measures from first
    # sign-in rather than sliding on every request. Passing a datetime
    # to set_expiry stores that instant in the session backend and
    # survives subsequent saves (unlike passing a seconds int, which
    # gets re-anchored to `now` each time the session is written).
    request.session.set_expiry(
        timezone.now() + timedelta(seconds=settings.SESSION_COOKIE_AGE),
    )
    _stamp_last_login(session_state.claims.email)


def _stamp_last_login(email: str | None) -> None:
    # Best-effort update — a failure here must not break authentication,
    # so we swallow any exception and log it for the admin dashboard to
    # notice a stale timestamp. Imported lazily to keep this module free
    # of an ORM import at module load time (helps app-registry ordering
    # during test-runner boot).
    if not email:
        return
    try:
        from cleanforce_identity.models import PlatformUser  # noqa: PLC0415

        PlatformUser.objects.filter(email=email).update(last_login_at=timezone.now())
    except Exception:  # noqa: BLE001 — best-effort telemetry
        _LAST_LOGIN_LOGGER.exception(
            "Failed to stamp last_login_at for platform user %s",
            email,
        )
