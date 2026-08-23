from __future__ import annotations

from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationResourceEnvelope,
    AuthorizationScopeKind,
)
from backend_platform.authorization.runtime.evaluator import evaluate_authorization_plan
from backend_platform.authorization.runtime.plans import (
    AuthorizationActorContext,
    AuthorizationEvaluationPlan,
    AuthorizationEvaluationRequest,
    AuthorizationResolvedGrant,
)


def build_governance_decision(
    *,
    actor: AuthorizationActorContext,
    capability_key: str,
    scope_kind: AuthorizationScopeKind,
    scope_id: str,
    app_slug: str,
    resource_type: str,
    is_allowed: bool,
    origin_assignment_ids: tuple[str, ...] = (),
    origin_kinds: tuple[str, ...] = (),
    policy_version: str,
) -> AuthorizationDecision:
    resource = AuthorizationResourceEnvelope(
        app_slug=app_slug,
        resource_type=resource_type,
        resource_id=scope_id,
        scope_kind=scope_kind,
        scope_id=scope_id,
    )
    grants = (
        (
            AuthorizationResolvedGrant(
                grant_id=f"{scope_id}:{capability_key}",
                capability_key=capability_key,
                scope_kind=scope_kind,
                scope_id=scope_id,
                origin_assignment_ids=origin_assignment_ids,
                origin_kinds=origin_kinds,
            ),
        )
        if is_allowed
        else ()
    )
    return evaluate_authorization_plan(
        AuthorizationEvaluationPlan(
            request=AuthorizationEvaluationRequest(
                actor=actor,
                capability_key=capability_key,
                resource=resource,
            ),
            matched_grants=grants,
            guards=(),
            policy_version=policy_version,
        )
    )
