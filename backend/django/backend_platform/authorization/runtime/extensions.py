from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import TYPE_CHECKING

from backend_platform.authorization.runtime.contracts import (
    AuthorizationResourceEnvelope,
    AuthorizationScopeKind,
)
from backend_platform.contracts import ProjectionContract

if TYPE_CHECKING:
    from backend_platform.authorization.runtime.plans import AuthorizationActorContext


class AuthorizationDelegationRecord(ProjectionContract):
    delegation_id: str
    delegator_subject_id: str
    delegate_subject_id: str
    delegator_principal_id: str | None = None
    delegate_principal_id: str | None = None
    authority_identity_id: str
    authority_scope_id: str | None = None
    scope_kind: AuthorizationScopeKind
    scope_id: str
    delegated_capability_keys: tuple[str, ...] = ()
    restrictions: tuple[str, ...] = ()
    reason: str | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class AuthorizationImpersonationSession(ProjectionContract):
    session_id: str
    principal_id: str | None = None
    actor_id: str
    actor_display_name: str | None = None
    effective_subject_id: str
    effective_subject_display_name: str | None = None
    authority_identity_id: str
    authority_scope_id: str | None = None
    reason: str
    scope_kind: AuthorizationScopeKind | None = None
    scope_id: str | None = None
    restrictions: tuple[str, ...] = ()
    started_at: datetime | None = None
    ends_at: datetime | None = None


class AuthorizationExtensionBundle(ProjectionContract):
    impersonation_session: AuthorizationImpersonationSession | None = None
    delegations: tuple[AuthorizationDelegationRecord, ...] = ()


AuthorizationDelegationResolver = Callable[
    ["AuthorizationActorContext", AuthorizationResourceEnvelope],
    tuple[AuthorizationDelegationRecord, ...],
]
AuthorizationImpersonationResolver = Callable[
    ["AuthorizationActorContext"],
    AuthorizationImpersonationSession | None,
]
