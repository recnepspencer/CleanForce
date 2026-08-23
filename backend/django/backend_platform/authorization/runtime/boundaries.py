from __future__ import annotations

from django.http import HttpRequest
from ninja.errors import HttpError

from backend_platform.authorization.runtime.context import current_authorization_scope_id
from backend_platform.authorization.runtime.contracts import AuthorizationResourceEnvelope
from backend_platform.authorization.runtime.errors import (
    AuthenticationRequiredError,
    InactiveIdentityError,
)
from backend_platform.authorization.runtime.identity import (
    PlatformIdentityContext,
    resolve_identity,
)
from backend_platform.authorization.runtime.projections import (
    AuthorizationGrantProjection,
    AuthorizationSubjectProjection,
    build_identity_authorization_subject_projection,
    evaluate_projected_capability,
)
from backend_platform.contracts import ProjectionContract


class AuthorizationBoundaryArtifact(ProjectionContract):
    identity: object
    subject: AuthorizationSubjectProjection
    decision: object


def require_authenticated_boundary(
    request: HttpRequest,
    *,
    purpose_of_use: str = "platform.boundary.authenticated",
) -> AuthorizationBoundaryArtifact:
    cached = getattr(request, "_authz_authenticated_boundary_artifact", None)
    if isinstance(cached, AuthorizationBoundaryArtifact):
        return cached
    identity = _read_authenticated_identity(request)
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
    _record_boundary_decision(request, decision)
    artifact = AuthorizationBoundaryArtifact(identity=identity, subject=subject, decision=decision)
    request._authz_authenticated_boundary_artifact = artifact
    return artifact


def read_recorded_boundary_decisions(request: HttpRequest) -> tuple[object, ...]:
    recorded = getattr(request, "_authz_boundary_decisions", ())
    return tuple(recorded)


def _record_boundary_decision(request: HttpRequest, decision: object) -> None:
    existing = list(getattr(request, "_authz_boundary_decisions", ()))
    existing.append(decision)
    request._authz_boundary_decisions = tuple(existing)


def _read_authenticated_identity(request: HttpRequest) -> PlatformIdentityContext:
    try:
        return resolve_identity(request)
    except HttpError as exc:
        raise _translate_identity_error(exc) from exc


def _translate_identity_error(exc: HttpError) -> HttpError:
    error_code = getattr(exc, "code", None)
    if getattr(error_code, "value", error_code) == "authentication_required":
        return AuthenticationRequiredError(message=str(exc))
    if getattr(error_code, "value", error_code) == "inactive_identity":
        return InactiveIdentityError()
    return exc
