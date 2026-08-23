from __future__ import annotations

from http.cookies import SimpleCookie
from importlib import import_module
from typing import TYPE_CHECKING

from django.conf import settings
from django.http import HttpRequest
from pydantic import ConfigDict

from backend_platform.authorization.runtime.identity import resolve_identity
from backend_platform.contracts import StrictContract

if TYPE_CHECKING:
    from backend_platform.authorization.runtime.boundaries import AuthorizationBoundaryArtifact


class RealtimeConnectionContext(StrictContract):
    request: HttpRequest
    identity: object
    boundary_decisions: tuple[object, ...] = ()
    model_config = ConfigDict(
        arbitrary_types_allowed=True,
    )

    @property
    def session(self):
        return self.request.session

    @property
    def cookies(self) -> dict[str, str]:
        return self.request.COOKIES


def build_websocket_request(scope: dict[str, object]) -> HttpRequest:
    request = HttpRequest()
    request.method = "GET"
    request.path = str(scope.get("path", ""))
    request.path_info = request.path
    request.META["SERVER_NAME"] = "realtime"
    request.META["SERVER_PORT"] = "0"
    request.META["HTTP_HOST"] = "realtime"
    request.COOKIES = _parse_cookies(scope)
    request.session = _load_session(request.COOKIES)
    return request


def require_websocket_connection_context(scope: dict[str, object]) -> RealtimeConnectionContext:
    request = build_websocket_request(scope)
    boundary = resolve_realtime_authenticated_boundary(request)
    return RealtimeConnectionContext(
        request=request,
        identity=boundary.identity,
        boundary_decisions=(boundary.decision,),
    )


def resolve_realtime_authenticated_boundary(
    request: HttpRequest,
    *,
    purpose_of_use: str = "platform.boundary.authenticated",
) -> AuthorizationBoundaryArtifact:
    from backend_platform.authorization.runtime.boundaries import AuthorizationBoundaryArtifact
    from backend_platform.authorization.runtime.context import current_authorization_scope_id
    from backend_platform.authorization.runtime.contracts import AuthorizationResourceEnvelope
    from backend_platform.authorization.runtime.projections import (
        AuthorizationGrantProjection,
        build_identity_authorization_subject_projection,
        evaluate_projected_capability,
    )

    identity = resolve_identity(request)
    authority_scope_id = current_authorization_scope_id()
    subject = build_identity_authorization_subject_projection(
        identity,
        request=request,
        purpose_of_use=purpose_of_use,
        relationship_facts=(),
    )
    decision = evaluate_projected_capability(
        subject=subject,
        resource=AuthorizationResourceEnvelope(
            app_slug="platform",
            resource_type="identity",
            resource_id=str(identity.user_id),
            scope_kind="identity",
            scope_id=str(identity.user_id),
            authority_scope_id=authority_scope_id,
            owner_ids=(str(identity.user_id),),
        ),
        capability_key="platform.identity.authenticated",
        grant_projections=(
            AuthorizationGrantProjection(
                grant_id=f"authenticated-session:{identity.user_id}",
                capability_key="platform.identity.authenticated",
                scope_kind="identity",
                scope_id=str(identity.user_id),
                origin_assignment_ids=(f"authenticated_session:{identity.user_id}",),
                origin_kinds=("authenticated_session",),
            ),
        ),
        policy_version="platform.boundary.v1",
    )
    return AuthorizationBoundaryArtifact(identity=identity, subject=subject, decision=decision)


def _parse_cookies(scope: dict[str, object]) -> dict[str, str]:
    headers = scope.get("headers", [])
    if not isinstance(headers, list):
        return {}
    cookie_header = ""
    for name, value in headers:
        if name == b"cookie":
            cookie_header = value.decode("latin1")
            break
    if not cookie_header:
        return {}
    parsed = SimpleCookie()
    parsed.load(cookie_header)
    return {key: morsel.value for key, morsel in parsed.items()}


def _load_session(cookies: dict[str, str]):
    session_engine = import_module(settings.SESSION_ENGINE)
    session_store = session_engine.SessionStore(cookies.get(settings.SESSION_COOKIE_NAME))
    session_store.load()
    return session_store


__all__ = [
    "RealtimeConnectionContext",
    "build_websocket_request",
    "require_websocket_connection_context",
    "resolve_realtime_authenticated_boundary",
]
