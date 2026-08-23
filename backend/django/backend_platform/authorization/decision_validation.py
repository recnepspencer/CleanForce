"""Bind a pure evaluator's answer back to the authority-issued facts it received."""

from __future__ import annotations

from backend_platform.authorization.decisions import AuthorizationDecision
from backend_platform.authorization.fact_validation import AuthorizationFactViolation
from backend_platform.authorization.facts import AuthorizationFacts
from backend_platform.authorization.plans import AuthorizationPlanDefinition


def validate_authorization_decision(
    plan: AuthorizationPlanDefinition,
    facts: AuthorizationFacts,
    decision: AuthorizationDecision,
) -> AuthorizationDecision:
    trace = decision.trace
    context = facts.context
    expected_identity = (
        context.principal_id,
        context.actor_id,
        context.effective_subject_id,
    )
    if (trace.principal_id, trace.actor_id, trace.effective_subject_id) != expected_identity:
        raise AuthorizationFactViolation("authorization decision replaced the acting identity")
    if (trace.policy_id, trace.capability_id, trace.posture) != (
        plan.policy_id,
        plan.capability_id,
        plan.posture,
    ):
        raise AuthorizationFactViolation("authorization decision replaced its compiled policy")
    if (trace.scope_kind, trace.scope_id) != (facts.scope_kind, facts.scope_id):
        raise AuthorizationFactViolation("authorization decision replaced the resource scope")
    if (trace.resource_type, trace.resource_id) != (
        facts.resource_type,
        facts.resource_id,
    ):
        raise AuthorizationFactViolation("authorization decision replaced the resource identity")
    if (trace.authority_identity_id, trace.authority_scope_id) != (
        facts.authority_identity_id,
        facts.authority_scope_id,
    ):
        raise AuthorizationFactViolation("authorization decision replaced authority provenance")
    _validate_extension_trace(facts, decision)
    _validate_referenced_facts(facts, decision)
    return decision


def _validate_extension_trace(
    facts: AuthorizationFacts,
    decision: AuthorizationDecision,
) -> None:
    trace = decision.trace
    extensions = facts.extensions
    if trace.acting_mode is not extensions.acting_mode:
        raise AuthorizationFactViolation("authorization decision replaced the acting mode")
    expected_session = extensions.impersonation.session_id if extensions.impersonation else None
    if trace.impersonation_session_id != expected_session:
        raise AuthorizationFactViolation("authorization decision replaced impersonation provenance")
    if trace.delegation_ids != tuple(item.delegation_id for item in extensions.delegations):
        raise AuthorizationFactViolation("authorization decision replaced delegation provenance")
    override = extensions.break_glass
    claimed_override = (
        trace.override_capability_id,
        trace.override_reason,
        trace.override_evidence,
    )
    allowed_overrides = {
        (None, None, ()),
        (
            override.capability_id,
            override.reason,
            override.evidence,
        )
        if override
        else (None, None, ()),
    }
    if claimed_override not in allowed_overrides:
        raise AuthorizationFactViolation("authorization decision invented override provenance")


def _validate_referenced_facts(
    facts: AuthorizationFacts,
    decision: AuthorizationDecision,
) -> None:
    trace = decision.trace
    grant_ids = {item.grant_id for item in facts.grants}
    referenced_grants = set(trace.grant_ids)
    referenced_grants.update(
        grant_id
        for pathway in trace.matched_pathways
        for grant_id in pathway.candidate_grants_considered
    )
    if not referenced_grants <= grant_ids:
        raise AuthorizationFactViolation("authorization decision invented grant provenance")


__all__ = ["validate_authorization_decision"]
