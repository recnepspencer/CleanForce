"""Authorization behavior shared by typed request contracts."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, TypeVar, cast

from backend_platform.authorization.runtime.context import current_authorization_scope_id
from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationDecisionOutcome,
)
from backend_platform.requests.access_lowering import lower_declared_access_resource
from backend_platform.requests.errors import RequestBindingError

if TYPE_CHECKING:
    from backend_platform.authorization.policy.decisions import (
        AccessActionDecision,
        VisibilityDecision,
    )
    from backend_platform.requests.contracts import RequestContract

ResourceT = TypeVar("ResourceT")


class RequestAccessMixin:
    def cache_access_action_decision(self, decision: AccessActionDecision) -> None:
        object.__setattr__(self, "_access_action_decision", decision)

    def access_action_decision(self) -> AccessActionDecision | None:
        return self._access_action_decision

    def require_access_action_decision(self) -> AccessActionDecision:
        decision = self.access_action_decision()
        if decision is None:
            raise RequestBindingError(
                "Request access action decision was required but not evaluated."
            )
        return decision

    def access_action_authorization_decision(self) -> AuthorizationDecision | None:
        decision = self.access_action_decision()
        if decision is None:
            return None
        return _authorization_decision_from_access_action_decision(decision)

    def require_access_action_authorization_decision(self) -> AuthorizationDecision:
        decision = self.access_action_authorization_decision()
        if decision is None:
            raise RequestBindingError(
                "Request authorization decision was required but the access action decision was not evaluated."
            )
        return decision

    def cache_visibility_decision(self, decision: VisibilityDecision) -> None:
        object.__setattr__(self, "_visibility_decision", decision)

    def visibility_decision(self) -> VisibilityDecision | None:
        return self._visibility_decision

    def require_visibility_decision(self) -> VisibilityDecision:
        decision = self.visibility_decision()
        if decision is None:
            raise RequestBindingError("Request visibility decision was required but not evaluated.")
        return decision

    def visibility_authorization_decision(self) -> AuthorizationDecision | None:
        decision = self.visibility_decision()
        if decision is None:
            return None
        return _authorization_decision_from_visibility_decision(decision)

    def resolve_access_action_decision(
        self,
        *,
        policy_spec: object,
        resolved_models: Mapping[str, object],
    ) -> AccessActionDecision:
        from backend_platform.authorization.policy.runtime.evaluator import evaluate_action
        from backend_platform.authorization.policy.runtime.planner import build_action_plan

        cached = self.access_action_decision()
        if cached is not None:
            return cached
        facts = self.build_access_facts(
            policy_spec=policy_spec,
            resolved_models=resolved_models,
        )
        decision = evaluate_action(build_action_plan(action=cast(object, policy_spec), facts=facts))
        self.cache_access_action_decision(decision)
        return decision

    def resolve_visibility_decision(
        self,
        *,
        policy_spec: object,
        resolved_models: Mapping[str, object],
    ) -> VisibilityDecision:
        from backend_platform.authorization.policy.runtime.evaluator import evaluate_visibility
        from backend_platform.authorization.policy.runtime.planner import build_visibility_plan

        cached = self.visibility_decision()
        if cached is not None:
            return cached
        facts = self.build_access_facts(
            policy_spec=policy_spec,
            resolved_models=resolved_models,
        )
        decision = evaluate_visibility(
            build_visibility_plan(visibility=cast(object, policy_spec), facts=facts)
        )
        self.cache_visibility_decision(decision)
        return decision

    def require_boundary_authorization_decision(self) -> AuthorizationDecision:
        action_decision = self.access_action_authorization_decision()
        if action_decision is not None:
            return action_decision
        visibility_decision = self.visibility_authorization_decision()
        if visibility_decision is not None:
            return visibility_decision
        raise RequestBindingError(
            "Request boundary authorization decision was required but no access action or visibility decision was evaluated."
        )

    def attach_boundary_authorization(self, resource: ResourceT) -> ResourceT:
        return _resource_with_updates(
            resource,
            authorization_decision=self.require_boundary_authorization_decision(),
        )

    def attach_boundary_decisions(self, resource: ResourceT) -> ResourceT:
        return _resource_with_updates(
            resource,
            boundary_decisions=self.boundary_decisions,
        )

    def build_access_actor_context(self) -> object:
        from backend_platform.authorization.policy.actors import (
            AccessActingMode,
            AccessActorContext,
            normalize_access_proof_keys,
        )

        identity = self.require_identity()
        if isinstance(identity, AccessActorContext):
            return identity
        if hasattr(identity, "user_id"):
            user_id = str(identity.user_id)
            actor_user_id = getattr(identity, "actor_user_id", None)
            principal_id = getattr(identity, "principal_id", None)
            is_impersonating = bool(getattr(identity, "is_impersonating", False))
            acting_mode = (
                AccessActingMode.IMPERSONATION if is_impersonating else AccessActingMode.SELF
            )
            actor_id = str(actor_user_id or user_id)
            proof_keys = normalize_access_proof_keys(
                tuple(
                    decision.capability_key
                    for decision in self.boundary_decisions
                    if decision.outcome == AuthorizationDecisionOutcome.ALLOW
                )
            )
            return AccessActorContext(
                principal_id=str(principal_id or actor_user_id or user_id),
                actor_id=actor_id,
                effective_subject_id=user_id,
                authority_identity_id=user_id,
                authority_scope_id=current_authorization_scope_id(),
                proof_keys=proof_keys,
                acting_mode=acting_mode,
                is_impersonating=is_impersonating,
                auth_strength=getattr(identity, "auth_strength", None),
                purpose_of_use=getattr(identity, "purpose_of_use", None),
            )
        raise RequestBindingError(
            "Request identity could not be lowered into an access actor context."
        )

    def build_access_resource(self, *, resolved_models: Mapping[str, object]) -> object:
        if resolved_models:
            return tuple(resolved_models.values())[-1]
        policy_spec = self.declared_access_policy_spec()
        if policy_spec is not None:
            lowered = lower_declared_access_resource(
                request=cast("RequestContract[object, object, object, object, object]", self),
                policy_spec=policy_spec,
            )
            if lowered.lowered:
                return lowered.resource
        path = self.path
        if path is not None:
            return path
        raise RequestBindingError(
            "Access evaluation requires a resolved resource; override build_access_resource() when no bound model or route artifact is available."
        )

    def build_access_facts(
        self,
        *,
        policy_spec: object,
        resolved_models: Mapping[str, object],
    ) -> object:
        policy_owner = cast(type[object] | None, getattr(policy_spec, "policy_owner", None))
        fact_set_type = getattr(policy_owner, "fact_set", None)
        if not isinstance(fact_set_type, type):
            raise RequestBindingError(
                "Access policy declarations must resolve to a concrete fact set before evaluation."
            )
        fact_set = fact_set_type()
        return fact_set.snapshot(
            self.build_access_actor_context(),
            self.build_access_resource(resolved_models=resolved_models),
        )


def _authorization_decision_from_access_action_decision(
    decision: AccessActionDecision,
) -> AuthorizationDecision:
    from backend_platform.authorization.runtime.contracts import (
        AuthorizationDecision,
        AuthorizationDecisionOutcome,
        AuthorizationDecisionTrace,
    )

    trace = decision.trace
    authorization_trace = None
    if trace is not None:
        authorization_trace = AuthorizationDecisionTrace(
            capability_key=trace.capability_key,
            principal_id=trace.principal_id,
            actor_id=trace.actor_id,
            effective_subject_id=trace.effective_subject_id,
            authority_identity_id=trace.authority_identity_id,
            authority_scope_id=trace.authority_scope_id,
            scope_kind=trace.scope_kind,
            scope_id=trace.scope_id,
            assignment_ids_considered=trace.assignment_ids_considered,
            candidate_grants_considered=trace.candidate_grants_considered,
            candidate_grant_labels_considered=trace.candidate_grant_labels_considered,
            guard_codes_applied=trace.guard_codes_applied,
            reason_codes=trace.reason_codes,
            decisive_pathway=trace.decisive_pathway,
            matched_policy_rule=trace.matched_policy_rule,
            grant_origin=trace.grant_origin,
            decisive_grant_label=trace.decisive_grant_label,
            policy_version=trace.policy_version,
            detail_level=trace.detail_level,
        )
    return AuthorizationDecision(
        capability_key=decision.capability_key,
        outcome=AuthorizationDecisionOutcome(decision.outcome.value),
        trace=authorization_trace,
    )


def _authorization_decision_from_visibility_decision(
    decision: VisibilityDecision,
) -> AuthorizationDecision:
    from backend_platform.authorization.runtime.contracts import (
        AuthorizationDecision,
        AuthorizationDecisionOutcome,
        AuthorizationDecisionTrace,
    )

    trace = decision.trace
    authorization_trace = None
    if trace is not None:
        authorization_trace = AuthorizationDecisionTrace(
            capability_key=trace.capability_key,
            principal_id=trace.principal_id,
            actor_id=trace.actor_id,
            effective_subject_id=trace.effective_subject_id,
            authority_identity_id=trace.authority_identity_id,
            authority_scope_id=trace.authority_scope_id,
            scope_kind=trace.scope_kind,
            scope_id=trace.scope_id,
            assignment_ids_considered=trace.assignment_ids_considered,
            candidate_grants_considered=trace.candidate_grants_considered,
            candidate_grant_labels_considered=trace.candidate_grant_labels_considered,
            guard_codes_applied=trace.guard_codes_applied,
            reason_codes=trace.reason_codes,
            decisive_pathway=trace.decisive_pathway,
            matched_policy_rule=trace.matched_policy_rule,
            grant_origin=trace.grant_origin,
            decisive_grant_label=trace.decisive_grant_label,
            policy_version=trace.policy_version,
            detail_level=trace.detail_level,
        )
    return AuthorizationDecision(
        capability_key=decision.capability_key,
        outcome=AuthorizationDecisionOutcome(decision.outcome.value),
        trace=authorization_trace,
    )


def _resource_with_updates(resource: ResourceT, **updates: object) -> ResourceT:
    if hasattr(resource, "model_copy"):
        return cast(ResourceT, resource.model_copy(update=updates))
    raise RequestBindingError(
        f"Resource '{type(resource).__name__}' does not support model_copy(update=...) for boundary proof attachment."
    )


__all__ = ["RequestAccessMixin"]
