from __future__ import annotations

from typing import Any
from uuid import UUID

from django.http import Http404, HttpRequest, HttpResponse

from cleanforce_identity.authentication.facade import (
    begin_browser_login as start_browser_login,
)
from cleanforce_identity.authentication.facade import (
    complete_browser_saml_login as finish_browser_saml_login,
)
from cleanforce_identity.authentication.facade import (
    end_browser_session as perform_browser_logout,
)
from cleanforce_identity.authentication.facade import (
    read_identity_provider_saml_settings as read_saml_settings,
)
from cleanforce_identity.authentication.facade import (
    read_service_provider_metadata as read_saml_metadata,
)
from cleanforce_identity.sessions.contracts.authenticated_session import (
    AuthenticatedSessionState,
)
from cleanforce_identity.sessions.errors import InvalidAuthenticatedSessionError
from cleanforce_identity.sessions.facade import (
    read_authenticated_session_payload as build_authenticated_session_payload,
)
from cleanforce_identity.sessions.facade import (
    read_authenticated_session_state as read_authenticated_session,
)
from cleanforce_identity.sessions.session_keys import (
    IDENTITY_CLAIMS_SESSION_KEY,
    IDENTITY_EMAIL_SESSION_KEY,
    IDENTITY_NAME_SESSION_KEY,
    IDENTITY_SUBJECT_SESSION_KEY,
)
from cleanforce_identity.users.contracts.identity_records import (
    ActiveIdentityProof,
    ActiveIdentityRecord,
)
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.facade import (
    current_actor_identity as read_current_actor_identity,
)
from cleanforce_identity.users.facade import (
    current_identity as read_current_identity,
)
from cleanforce_identity.users.facade import (
    issue_active_identity_proof,
    require_active_identity_proof,
)
from cleanforce_identity.users.facade import (
    read_authenticated_user_from_session_state as read_user_from_session_state,
)
from cleanforce_identity.users.facade import (
    read_user_projection_for_identity as read_projection_for_identity,
)
from cleanforce_identity.users.projections.user import PlatformUserProjection
from cleanforce_identity.users.selectors.user_records import read_user_record_by_id


def begin_browser_login(request: HttpRequest) -> HttpResponse:
    return start_browser_login(request)


def complete_browser_saml_login(request: HttpRequest) -> HttpResponse:
    return finish_browser_saml_login(request)


def read_service_provider_metadata(request: HttpRequest) -> HttpResponse:
    return read_saml_metadata(request)


def end_browser_session(request: HttpRequest) -> HttpResponse:
    return perform_browser_logout(request)


def read_authenticated_user(request: HttpRequest) -> PlatformUserProjection:
    session_state: AuthenticatedSessionState = read_authenticated_session(request)
    return read_authenticated_user_from_session_state(session_state)


def current_identity(request: HttpRequest) -> ActiveIdentityRecord:
    return read_current_identity(request)


def current_identity_proof(request: HttpRequest) -> ActiveIdentityProof:
    return issue_active_identity_proof(request)


def current_actor_identity(request: HttpRequest) -> ActiveIdentityRecord:
    return read_current_actor_identity(request)


def identity_is_present(request: HttpRequest) -> bool:
    return bool(request.session.get(IDENTITY_CLAIMS_SESSION_KEY))


def apply_api_key_identity(
    request: HttpRequest,
    identity: tuple[str, str, str | None],
) -> None:
    subject, _, _ = identity
    try:
        user_id = UUID(str(subject))
    except (TypeError, ValueError) as exc:
        raise InvalidAuthenticatedSessionError("API-key identity subject is invalid") from exc
    try:
        user = read_user_record_by_id(user_id)
    except Http404 as exc:
        raise InvalidAuthenticatedSessionError("API-key identity user does not exist") from exc
    if not user.is_active:
        raise InactiveIdentityRecordError()

    request.session[IDENTITY_CLAIMS_SESSION_KEY] = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.full_name,
    }
    request.session[IDENTITY_SUBJECT_SESSION_KEY] = str(user.id)
    request.session[IDENTITY_EMAIL_SESSION_KEY] = user.email
    request.session[IDENTITY_NAME_SESSION_KEY] = user.full_name


def current_user(request: HttpRequest) -> PlatformUserProjection:
    return read_authenticated_user(request)


def read_identity_provider_saml_settings(request: HttpRequest) -> dict[str, Any]:
    return read_saml_settings(request)


def read_authenticated_session_payload(
    session_state: AuthenticatedSessionState,
) -> dict[str, Any]:
    return build_authenticated_session_payload(session_state)


def read_authenticated_user_from_session_state(
    session_state: AuthenticatedSessionState,
) -> PlatformUserProjection:
    return read_user_from_session_state(session_state)


def read_user_projection_for_identity(
    identity: ActiveIdentityRecord,
) -> PlatformUserProjection:
    return read_projection_for_identity(identity)


__all__ = [
    "ActiveIdentityRecord",
    "current_actor_identity",
    "current_identity",
    "current_identity_proof",
    "apply_api_key_identity",
    "identity_is_present",
    "require_active_identity_proof",
]
