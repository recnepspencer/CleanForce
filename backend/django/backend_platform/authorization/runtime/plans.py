from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from backend_platform.authorization.runtime.contracts import (
    AuthorizationResourceEnvelope,
    AuthorizationScopeKind,
)
from backend_platform.authorization.runtime.extensions import (
    AuthorizationDelegationRecord,
    AuthorizationImpersonationSession,
)
from backend_platform.contracts import ProjectionContract


class AuthorizationGuardEffect(StrEnum):
    HARD_DENY = "hard_deny"
    ADVISORY = "advisory"
    OVERRIDE_ELIGIBLE = "override_eligible"
    APPLICABILITY = "applicability"


class AuthorizationActingMode(StrEnum):
    SELF = "self"
    IMPERSONATION = "impersonation"
    DELEGATION = "delegation"
    SYSTEM = "system"


class AuthorizationActorContext(ProjectionContract):
    principal_id: str
    actor_id: str
    effective_subject_id: str
    authority_identity_id: str
    authority_scope_id: str
    proof_keys: tuple[str, ...] = ()
    acting_mode: AuthorizationActingMode = AuthorizationActingMode.SELF
    is_impersonating: bool = False
    auth_strength: str | None = None
    purpose_of_use: str | None = None


class AuthorizationResolvedGrant(ProjectionContract):
    grant_id: str
    grant_label: str | None = None
    capability_key: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    origin_assignment_ids: tuple[str, ...] = ()
    origin_kinds: tuple[str, ...] = ()


class AuthorizationGuardEvaluation(ProjectionContract):
    code: str
    effect: AuthorizationGuardEffect
    is_triggered: bool = True


class AuthorizationEvaluationRequest(ProjectionContract):
    actor: AuthorizationActorContext
    capability_key: str
    resource: AuthorizationResourceEnvelope


class AuthorizationEvaluationPlan(ProjectionContract):
    request: AuthorizationEvaluationRequest
    matched_grants: tuple[AuthorizationResolvedGrant, ...] = ()
    guards: tuple[AuthorizationGuardEvaluation, ...] = ()
    delegation_records: tuple[AuthorizationDelegationRecord, ...] = ()
    impersonation_session: AuthorizationImpersonationSession | None = None
    policy_version: str | None = None


AuthorizationPlanResolver = Callable[[AuthorizationEvaluationRequest], AuthorizationEvaluationPlan]
