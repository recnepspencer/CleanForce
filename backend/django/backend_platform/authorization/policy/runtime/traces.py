from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from backend_platform.authorization.policy.decisions import (
    AccessDecisionOutcome,
    AccessDecisionTrace,
    AccessEvidenceRef,
    AccessMatchedPathway,
)
from backend_platform.authorization.policy.runtime.compiled import AccessExecutionPlan


class _RuleLike(Protocol):
    condition_key: str
    effect: str


class _MatchedRuleLike(Protocol):
    rule: _RuleLike
    assignment_ids_considered: tuple[str, ...]
    candidate_grants_considered: tuple[str, ...]
    guard_codes: tuple[str, ...]
    reason_codes: tuple[str, ...]
    evidence_keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class _TraceComponents:
    assignments: tuple[str, ...]
    grants: tuple[str, ...]
    grant_labels: tuple[str, ...]
    guards: tuple[str, ...]
    reasons: tuple[str, ...]
    evidence: tuple[str, ...]
    decisive_rule: _MatchedRuleLike | None
    pathways: tuple[AccessMatchedPathway, ...]


def build_access_trace(
    plan: AccessExecutionPlan,
    *,
    matched_rules: tuple[_MatchedRuleLike, ...],
    outcome: AccessDecisionOutcome,
) -> AccessDecisionTrace:
    components = _trace_components(matched_rules, outcome, plan.compiled.decision_kind)
    actor = plan.facts.actor
    resource = plan.facts.resource
    return AccessDecisionTrace(
        capability_key=plan.compiled.capability_key,
        principal_id=actor.principal_id,
        actor_id=actor.actor_id,
        effective_subject_id=actor.effective_subject_id,
        authority_identity_id=actor.authority_identity_id,
        authority_scope_id=actor.authority_scope_id,
        scope_kind=resource.scope_kind,
        scope_id=resource.scope_id,
        assignment_ids_considered=components.assignments,
        candidate_grants_considered=components.grants,
        candidate_grant_labels_considered=components.grant_labels,
        guard_codes_applied=components.guards,
        reason_codes=components.reasons,
        decisive_pathway=_decisive_pathway(
            components.decisive_rule,
            outcome,
        ),
        matched_policy_rule=(
            f"policy.rule.{components.decisive_rule.rule.condition_key}"
            if components.decisive_rule is not None
            else None
        ),
        decisive_grant_label=components.grant_labels[0] if components.grant_labels else None,
        grant_origin=(
            components.decisive_rule.rule.condition_key
            if components.decisive_rule is not None
            and components.decisive_rule.rule.effect == "allow"
            else None
        ),
        matched_pathways=components.pathways,
        evidence=tuple(
            AccessEvidenceRef(kind="fact", value=value) for value in components.evidence
        ),
        policy_version=f"{plan.compiled.capability.key}:{plan.compiled.policy_name}",
        compiled_plan_key=plan.compiled.compiled_plan_key,
    )


def _trace_components(
    matched_rules: tuple[_MatchedRuleLike, ...],
    outcome: AccessDecisionOutcome,
    decision_kind: str,
) -> _TraceComponents:
    grants = _values(matched_rules, lambda item: item.candidate_grants_considered)
    return _TraceComponents(
        assignments=_values(matched_rules, lambda item: item.assignment_ids_considered),
        grants=grants,
        grant_labels=tuple(grant.replace(":", " | ") for grant in grants),
        guards=_values(matched_rules, lambda item: item.guard_codes),
        reasons=_reason_codes(matched_rules, outcome, decision_kind),
        evidence=_values(matched_rules, lambda item: item.evidence_keys),
        decisive_rule=_select_decisive_rule(matched_rules),
        pathways=tuple(_pathway(rule) for rule in matched_rules),
    )


def _values(
    matched_rules: tuple[_MatchedRuleLike, ...],
    select: Callable[[_MatchedRuleLike], tuple[str, ...]],
) -> tuple[str, ...]:
    return _ordered_unique(
        value for matched_rule in matched_rules for value in select(matched_rule)
    )


def _reason_codes(
    matched_rules: tuple[_MatchedRuleLike, ...],
    outcome: AccessDecisionOutcome,
    decision_kind: str,
) -> tuple[str, ...]:
    reasons = list(_values(matched_rules, lambda item: item.reason_codes))
    reasons.extend(
        _ordered_unique(f"policy.rule.{item.rule.condition_key}" for item in matched_rules)
    )
    if not reasons:
        reasons.append(f"access.{decision_kind}.{outcome.value}")
    effect_reason = f"policy.effect.{outcome.value}"
    if effect_reason not in reasons:
        reasons.append(effect_reason)
    return tuple(reasons)


def _pathway(matched_rule: _MatchedRuleLike) -> AccessMatchedPathway:
    return AccessMatchedPathway(
        key=matched_rule.rule.condition_key,
        effect=matched_rule.rule.effect,
        reason_codes=matched_rule.reason_codes,
        guard_codes=matched_rule.guard_codes,
        assignment_ids_considered=matched_rule.assignment_ids_considered,
        candidate_grants_considered=matched_rule.candidate_grants_considered,
        evidence=tuple(
            AccessEvidenceRef(kind="fact", value=value) for value in matched_rule.evidence_keys
        ),
    )


def _ordered_unique(values: object) -> tuple[str, ...]:
    ordered: list[str] = []
    for value in values:
        if value not in ordered:
            ordered.append(value)
    return tuple(ordered)


def _select_decisive_rule(
    matched_rules: tuple[_MatchedRuleLike, ...],
) -> _MatchedRuleLike | None:
    for effect in ("deny", "advisory", "allow"):
        for matched_rule in matched_rules:
            if matched_rule.rule.effect == effect:
                return matched_rule
    return matched_rules[0] if matched_rules else None


def _decisive_pathway(
    decisive_rule: _MatchedRuleLike | None,
    outcome: AccessDecisionOutcome,
) -> str:
    if decisive_rule is not None:
        condition_key = decisive_rule.rule.condition_key
        return condition_key if condition_key == "no_candidate_grant" else f"rule:{condition_key}"
    return f"policy.effect:{outcome.value}"


__all__ = ["build_access_trace"]
