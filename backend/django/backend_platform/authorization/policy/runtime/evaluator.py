from __future__ import annotations

from backend_platform.authorization.policy.decisions import (
    AccessActionDecision,
    AccessDecisionOutcome,
    AccessDecisionTrace,
    VisibilityDecision,
)
from backend_platform.authorization.policy.policies.contracts import AccessOtherwiseCondition
from backend_platform.authorization.policy.runtime.compiled import (
    AccessExecutionPlan,
    CompiledAccessRule,
)
from backend_platform.authorization.policy.runtime.traces import build_access_trace
from backend_platform.authorization.policy.scope import CollectionScope
from backend_platform.contracts import StrictContract


class _MatchedRule(StrictContract):
    rule: CompiledAccessRule
    reason_codes: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    evidence_keys: tuple[str, ...] = ()


def evaluate_action(plan: AccessExecutionPlan) -> AccessActionDecision:
    matched_rules = _matched_rules(plan)
    outcome = _final_outcome(matched_rules)
    trace = _build_trace(plan, matched_rules=matched_rules, outcome=outcome)
    return AccessActionDecision(
        capability_key=plan.compiled.capability_key,
        outcome=outcome,
        trace=trace,
    )


def evaluate_visibility(plan: AccessExecutionPlan) -> VisibilityDecision:
    matched_rules = _matched_rules(plan)
    outcome = _final_outcome(matched_rules)
    trace = _build_trace(plan, matched_rules=matched_rules, outcome=outcome)
    advisory_reason_codes = tuple(
        reason_code
        for matched_rule in matched_rules
        if matched_rule.rule.effect == "advisory"
        for reason_code in matched_rule.reason_codes
    )
    return VisibilityDecision(
        capability_key=plan.compiled.capability_key,
        outcome=outcome,
        scope=_resolve_visibility_scope(matched_rules, outcome=outcome, plan=plan),
        trace=trace,
        advisory_reason_codes=advisory_reason_codes,
    )


def _matched_rules(plan: AccessExecutionPlan) -> tuple[_MatchedRule, ...]:
    matched: list[_MatchedRule] = []
    fallback_rules: list[CompiledAccessRule] = []
    for rule in plan.compiled.rules:
        if isinstance(rule.condition, AccessOtherwiseCondition):
            fallback_rules.append(rule)
            continue
        evaluation = rule.condition.evaluate(plan.facts)
        if not evaluation.matched:
            continue
        matched.append(
            _MatchedRule(
                rule=rule,
                reason_codes=evaluation.reason_codes,
                guard_codes=evaluation.guard_codes,
                assignment_ids_considered=evaluation.assignment_ids_considered,
                candidate_grants_considered=evaluation.candidate_grants_considered,
                evidence_keys=evaluation.evidence_keys,
            )
        )
    if matched:
        return tuple(matched)
    for fallback_rule in fallback_rules:
        evaluation = fallback_rule.condition.evaluate(plan.facts)
        matched.append(
            _MatchedRule(
                rule=fallback_rule,
                reason_codes=evaluation.reason_codes,
                guard_codes=evaluation.guard_codes,
                assignment_ids_considered=evaluation.assignment_ids_considered,
                candidate_grants_considered=evaluation.candidate_grants_considered,
                evidence_keys=evaluation.evidence_keys,
            )
        )
    return tuple(matched)


def _final_outcome(matched_rules: tuple[_MatchedRule, ...]) -> AccessDecisionOutcome:
    if any(matched.rule.effect == "deny" for matched in matched_rules):
        return AccessDecisionOutcome.DENY
    if any(matched.rule.effect == "advisory" for matched in matched_rules):
        return AccessDecisionOutcome.ADVISORY
    if any(matched.rule.effect == "allow" for matched in matched_rules):
        return AccessDecisionOutcome.ALLOW
    return AccessDecisionOutcome.DENY


def _resolve_visibility_scope(
    matched_rules: tuple[_MatchedRule, ...],
    *,
    outcome: AccessDecisionOutcome,
    plan: AccessExecutionPlan,
) -> CollectionScope:
    if outcome == AccessDecisionOutcome.DENY:
        return CollectionScope.none()
    for matched_rule in matched_rules:
        if matched_rule.rule.effect == "deny":
            continue
        scope_resolver = matched_rule.rule.scope_resolver
        if scope_resolver is None:
            continue
        return scope_resolver.resolve(plan.facts)
    if outcome in {AccessDecisionOutcome.ALLOW, AccessDecisionOutcome.ADVISORY}:
        return plan.facts.collection_scope
    return CollectionScope.none()


def _build_trace(
    plan: AccessExecutionPlan,
    *,
    matched_rules: tuple[_MatchedRule, ...],
    outcome: AccessDecisionOutcome,
) -> AccessDecisionTrace:
    return build_access_trace(plan, matched_rules=matched_rules, outcome=outcome)


__all__ = ["evaluate_action", "evaluate_visibility"]
