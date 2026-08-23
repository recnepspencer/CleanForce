from __future__ import annotations

from backend_platform.authorization.policy.bootstrap import ensure_global_access_capabilities_loaded
from backend_platform.authorization.policy.capabilities import capability_registry
from backend_platform.authorization.policy.facts import AccessFactKind, AccessFactSnapshot
from backend_platform.authorization.policy.policies.contracts import (
    AccessPolicyAction,
    AccessPolicyVisibility,
)
from backend_platform.authorization.policy.runtime.compiled import (
    AccessExecutionPlan,
    CompiledAccessPlan,
    CompiledAccessRule,
)


def compile_action(action: AccessPolicyAction) -> CompiledAccessPlan:
    ensure_global_access_capabilities_loaded()
    capability = capability_registry.resolve(action.capability_key)
    compiled_rules = tuple(
        CompiledAccessRule(
            effect=rule.effect.value,
            condition_key=getattr(rule.condition, "key", type(rule.condition).__name__),
            condition=rule.condition,
            required_fact_kinds=getattr(rule.condition, "required_fact_kinds", ()),
            scope_resolver=rule.scope_resolver,
        )
        for rule in action.rules
    )
    return CompiledAccessPlan(
        decision_kind="action",
        capability_key=action.capability_key,
        capability=capability,
        policy_name=action.name,
        compiled_plan_key=f"{action.capability_key}:action:{action.name}",
        rules=compiled_rules,
        required_fact_kinds=_required_fact_kinds_for_rules(compiled_rules),
    )


def compile_visibility(visibility: AccessPolicyVisibility) -> CompiledAccessPlan:
    ensure_global_access_capabilities_loaded()
    capability = capability_registry.resolve(visibility.capability_key)
    compiled_rules = tuple(
        CompiledAccessRule(
            effect=rule.effect.value,
            condition_key=getattr(rule.condition, "key", type(rule.condition).__name__),
            condition=rule.condition,
            required_fact_kinds=getattr(rule.condition, "required_fact_kinds", ()),
            scope_resolver=rule.scope_resolver,
        )
        for rule in visibility.rules
    )
    return CompiledAccessPlan(
        decision_kind="visibility",
        capability_key=visibility.capability_key,
        capability=capability,
        policy_name=visibility.name,
        compiled_plan_key=f"{visibility.capability_key}:visibility:{visibility.name}",
        rules=compiled_rules,
        required_fact_kinds=_required_fact_kinds_for_rules(compiled_rules),
    )


def build_action_plan(
    *, action: AccessPolicyAction, facts: AccessFactSnapshot
) -> AccessExecutionPlan:
    return AccessExecutionPlan(compiled=compile_action(action), facts=facts)


def build_visibility_plan(
    *,
    visibility: AccessPolicyVisibility,
    facts: AccessFactSnapshot,
) -> AccessExecutionPlan:
    return AccessExecutionPlan(compiled=compile_visibility(visibility), facts=facts)


def _required_fact_kinds_for_rules(
    rules: tuple[CompiledAccessRule, ...],
) -> tuple[AccessFactKind, ...]:
    ordered: list[AccessFactKind] = []
    for rule in rules:
        for fact_kind in rule.required_fact_kinds:
            if fact_kind not in ordered:
                ordered.append(fact_kind)
    return tuple(ordered)


__all__ = [
    "build_action_plan",
    "build_visibility_plan",
    "compile_action",
    "compile_visibility",
]
