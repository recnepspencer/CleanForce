from __future__ import annotations

from backend_platform.authorization.policy.capabilities import AccessCapabilityDefinition
from backend_platform.authorization.policy.facts import AccessFactKind, AccessFactSnapshot
from backend_platform.contracts import StrictContract


class CompiledAccessRule(StrictContract):
    effect: str
    condition_key: str
    condition: object
    required_fact_kinds: tuple[AccessFactKind, ...] = ()
    scope_resolver: object | None = None


class CompiledAccessPlan(StrictContract):
    decision_kind: str
    capability_key: str
    capability: AccessCapabilityDefinition
    policy_name: str
    compiled_plan_key: str
    rules: tuple[CompiledAccessRule, ...]
    required_fact_kinds: tuple[AccessFactKind, ...] = ()


class AccessExecutionPlan(StrictContract):
    compiled: CompiledAccessPlan
    facts: AccessFactSnapshot


__all__ = [
    "AccessExecutionPlan",
    "CompiledAccessPlan",
    "CompiledAccessRule",
]
