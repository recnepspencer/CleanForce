from __future__ import annotations

from django.http import HttpRequest

from cleanforce_identity.impersonation.facade import (
    read_actor_identity as read_session_actor_identity,
)
from cleanforce_identity.sessions.contracts.authenticated_session import (
    AuthenticatedSessionState,
)
from cleanforce_identity.users.contracts.identity_records import (
    ActiveIdentityProof,
    ActiveIdentityRecord,
)
from cleanforce_identity.users.policies import require_identity
from cleanforce_identity.users.projections.user import PlatformUserProjection
from cleanforce_identity.users.selectors import (
    resolve_authenticated_user_projection,
    resolve_user_projection_for_identity,
)


def _build_active_identity_proof_authority():
    issuer_token = object()

    def issue(request: HttpRequest) -> ActiveIdentityProof:
        return ActiveIdentityProof(
            identity=require_identity(request),
            issuer_token=issuer_token,
        )

    def verify(proof: ActiveIdentityProof) -> ActiveIdentityRecord:
        if proof.issuer_token is not issuer_token:
            raise PermissionError("Active identity proof is counterfeit")
        return proof.identity

    return issue, verify


issue_active_identity_proof, require_active_identity_proof = (
    _build_active_identity_proof_authority()
)
del _build_active_identity_proof_authority


def current_identity(request: HttpRequest) -> ActiveIdentityRecord:
    return require_identity(request)


def current_actor_identity(request: HttpRequest) -> ActiveIdentityRecord:
    return read_session_actor_identity(request)


def read_authenticated_user_from_session_state(
    session_state: AuthenticatedSessionState,
) -> PlatformUserProjection:
    return resolve_authenticated_user_projection(session_state)


def read_authenticated_user(request: HttpRequest) -> PlatformUserProjection:
    return read_user_projection_for_identity(current_identity(request))


def read_user_projection_for_identity(
    identity: ActiveIdentityRecord,
) -> PlatformUserProjection:
    cached = getattr(identity, "_cached_user_projection", None)
    if isinstance(cached, PlatformUserProjection):
        return cached
    projection = resolve_user_projection_for_identity(identity)
    object.__setattr__(identity, "_cached_user_projection", projection)
    return projection
