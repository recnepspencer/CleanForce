"""Pure evaluation: facts in, decision out, nothing fetched.

This module is the evaluate half of the split. It imports `facts`, `decisions`
and `vocabulary` and nothing else, and
`test_authorization_evaluators_reach_no_port` walks its reachable module set to
keep it that way. An evaluator that wanted to load a fact would have to import a
port, and that import is what fails.

Policies compose by wrapping. Each combinator takes an evaluator and returns
one, so the author writes the order in which the rules apply rather than
discovering it inside a single function with an argument for every axis.

Combinators capture only strings, tuples, enums and other evaluators, because
`callable_identity` folds a closure's captures into the deployment's identity
and refuses to canonicalize an arbitrary object. That constraint is why the
policy axes are separate wrappers instead of one configuration dataclass.
"""

from __future__ import annotations

from dataclasses import replace

from backend_platform.authorization.decisions import (
    AuthorizationDecision,
    AuthorizationTrace,
    MatchedPathway,
    VisibilityScope,
)
from backend_platform.authorization.facts import AuthorizationFacts, AuthorizationGrant
from backend_platform.authorization.plans import AuthorizationEvaluator
from backend_platform.authorization.vocabulary import (
    ActingMode,
    AuthorizationOutcome,
    PolicyPosture,
)


def allow_from_matching_grant(
    policy_id: str,
    capability_id: str,
    *,
    posture: PolicyPosture = PolicyPosture.ACTION,
) -> AuthorizationEvaluator:
    """Allow when the actor holds a grant for this capability, and say which one."""

    def evaluate(facts: AuthorizationFacts) -> AuthorizationDecision:
        matching = _matching_grants(facts, capability_id)
        trace = _grant_trace(facts, policy_id, capability_id, posture, matching)
        outcome = AuthorizationOutcome.ALLOW if matching else AuthorizationOutcome.DENY
        return AuthorizationDecision(outcome, trace)

    return evaluate


def _matching_grants(
    facts: AuthorizationFacts,
    capability_id: str,
) -> tuple[AuthorizationGrant, ...]:
    return tuple(
        grant
        for grant in facts.grants
        if grant.capability_id == capability_id
        and grant.scope_kind == facts.scope_kind
        and grant.scope_id == facts.scope_id
        and grant.subject_id == facts.context.effective_subject_id
    )


def _grant_trace(
    facts: AuthorizationFacts,
    policy_id: str,
    capability_id: str,
    posture: PolicyPosture,
    matching: tuple[AuthorizationGrant, ...],
) -> AuthorizationTrace:
    decisive = matching[0] if matching else None
    origins = tuple(dict.fromkeys(grant.origin for grant in matching))
    reason_codes = tuple(f"grant_origin.{origin}" for origin in origins)
    reason_codes = reason_codes + ("grant_matched",) if matching else ("no_candidate_grant",)
    assignments = tuple(
        assignment_id for grant in matching for assignment_id in grant.origin_assignment_ids
    )
    rule = f"policy.rule.{decisive.origin}" if decisive else "policy.rule.no_candidate_grant"
    pathway = MatchedPathway(
        key=rule,
        effect="allow" if decisive else "deny",
        reason_codes=reason_codes,
        assignment_ids_considered=assignments,
        candidate_grants_considered=tuple(grant.grant_id for grant in matching),
    )
    return replace(
        _context_trace(facts, policy_id, capability_id, posture),
        reason_codes=reason_codes,
        grant_ids=tuple(grant.grant_id for grant in matching),
        grant_labels=tuple(grant.label for grant in matching if grant.label),
        decisive_grant_label=decisive.label if decisive else None,
        grant_origin=decisive.origin if decisive else None,
        assignment_ids=assignments,
        decisive_pathway=(f"grant:{decisive.grant_id}" if decisive else "no_candidate_grant"),
        matched_policy_rule=rule,
        matched_pathways=(pathway,),
        policy_version=policy_id,
    )


def permitting_break_glass(
    inner: AuthorizationEvaluator,
    capability_id: str,
) -> AuthorizationEvaluator:
    """Turn a denial into a recorded override when break-glass was declared for it.

    The override is capability-scoped on purpose. A break-glass token minted for
    one capability that rescued any denial would be an ambient administrator
    credential wearing an audit trail.
    """

    def evaluate(facts: AuthorizationFacts) -> AuthorizationDecision:
        decision = inner(facts)
        override = facts.extensions.break_glass
        if (
            decision.outcome is not AuthorizationOutcome.ADVISORY
            or override is None
            or override.capability_id != capability_id
        ):
            return decision
        return AuthorizationDecision(
            AuthorizationOutcome.ALLOW,
            replace(
                decision.trace,
                reason_codes=decision.trace.reason_codes + ("override_applied",),
                override_capability_id=capability_id,
                override_reason=override.reason,
                override_evidence=override.evidence,
            ),
            decision.scope,
        )

    return evaluate


def through_delegation(
    inner: AuthorizationEvaluator,
    max_depth: int,
) -> AuthorizationEvaluator:
    """Refuse a delegation chain longer than the policy admits.

    Delegation is transitive, so without a declared ceiling an authority can be
    re-delegated indefinitely and the actor at the end holds it with no
    remaining relationship to the grantor.
    """

    def evaluate(facts: AuthorizationFacts) -> AuthorizationDecision:
        decision = inner(facts)
        extensions = facts.extensions
        if extensions.acting_mode is not ActingMode.DELEGATION:
            return decision
        if not decision.allowed or len(extensions.delegations) <= max_depth:
            return decision
        return AuthorizationDecision(
            AuthorizationOutcome.DENY,
            replace(
                decision.trace,
                reason_codes=decision.trace.reason_codes + ("delegation_too_deep",),
                decisive_pathway="delegation",
            ),
            decision.scope,
        )

    return evaluate


def narrowing_visibility(
    inner: AuthorizationEvaluator,
    scope_kind: str,
) -> AuthorizationEvaluator:
    """Attach the collection reach of a visibility allowance.

    The action posture answers "may this happen"; visibility answers the same
    question and additionally bounds which rows the answer covers. A denial
    carries `VisibilityScope.none()` rather than an empty allowance, so a caller
    that ignores the outcome and reads only the scope still sees nothing.
    """

    def evaluate(facts: AuthorizationFacts) -> AuthorizationDecision:
        decision = inner(facts)
        if not decision.allowed:
            return replace(decision, scope=VisibilityScope.none())
        owner = facts.context.effective_subject_id
        return replace(
            decision,
            scope=VisibilityScope(scope_kind, owner_ids=(owner,) if scope_kind == "owned" else ()),
        )

    return evaluate


def _context_trace(
    facts: AuthorizationFacts,
    policy_id: str,
    capability_id: str,
    posture: PolicyPosture,
) -> AuthorizationTrace:
    """The identity half of every trace, before any rule has had an opinion."""

    extensions = facts.extensions
    return AuthorizationTrace(
        policy_id=policy_id,
        capability_id=capability_id,
        posture=posture,
        principal_id=facts.context.principal_id,
        actor_id=facts.context.actor_id,
        effective_subject_id=facts.context.effective_subject_id,
        scope_kind=facts.scope_kind,
        scope_id=facts.scope_id,
        reason_codes=(),
        resource_type=facts.resource_type,
        resource_id=facts.resource_id,
        acting_mode=extensions.acting_mode,
        impersonation_session_id=(
            extensions.impersonation.session_id if extensions.impersonation else None
        ),
        delegation_ids=tuple(item.delegation_id for item in extensions.delegations),
        authority_identity_id=facts.authority_identity_id,
        authority_scope_id=facts.authority_scope_id,
    )


__all__ = [
    "allow_from_matching_grant",
    "narrowing_visibility",
    "permitting_break_glass",
    "through_delegation",
]
