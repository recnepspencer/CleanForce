from __future__ import annotations

from collections.abc import Callable

from backend_platform.authorization.policy.facts.contracts import AccessFactKind, AccessFactSnapshot
from backend_platform.authorization.policy.policies.contracts import (
    AccessNamedScopeResolver,
    AccessOtherwiseCondition,
    AccessPolicyAction,
    AccessPolicyDerived,
    AccessPolicyField,
    AccessPolicyResource,
    AccessPolicyScopeLocator,
    AccessPolicyVisibility,
    AccessPredicateCondition,
    AccessRuleClause,
    AccessRuleEffect,
    AccessStaticScopeResolver,
    AccessSubjectSetCondition,
    AccessSubjectSetResolver,
)
from backend_platform.authorization.policy.scope import CollectionScope


class _RuleEffectBuilder:
    def __init__(self, effect: AccessRuleEffect) -> None:
        self._effect = effect

    def if_(self, condition: object) -> AccessRuleClause:
        if not hasattr(condition, "evaluate"):
            raise TypeError("Access rule conditions must implement evaluate(facts).")
        return AccessRuleClause(effect=self._effect, condition=condition)


class _ScopedRuleClauseBuilder:
    def __init__(self, clause: AccessRuleClause) -> None:
        self._clause = clause

    def scope(self, scope_key: str | CollectionScope) -> AccessRuleClause:
        if isinstance(scope_key, CollectionScope):
            resolver = AccessStaticScopeResolver(key=scope_key.kind.value, scope=scope_key)
        else:
            resolver = AccessNamedScopeResolver(scope_key)
        return self._clause.model_copy(update={"scope_resolver": resolver})


class _RuleEffectFactory:
    def __init__(self, effect: AccessRuleEffect) -> None:
        self._effect = effect

    def if_(self, condition: object) -> _ScopedRuleClauseBuilder:
        return _ScopedRuleClauseBuilder(AccessRuleClause(effect=self._effect, condition=condition))

    def otherwise(self) -> _ScopedRuleClauseBuilder:
        return _ScopedRuleClauseBuilder(
            AccessRuleClause(effect=self._effect, condition=AccessOtherwiseCondition())
        )


class _PolicyActionBuilder:
    def __init__(self, *, name: str, capability_key: str) -> None:
        self._name = name
        self._capability_key = capability_key

    def rules(self, *rules: AccessRuleClause | _ScopedRuleClauseBuilder) -> AccessPolicyAction:
        return AccessPolicyAction(
            name=self._name,
            capability_key=self._capability_key,
            rules=_finalize_rule_clauses(rules),
        )


class _PolicyVisibilityBuilder:
    def __init__(self, *, name: str, capability_key: str) -> None:
        self._name = name
        self._capability_key = capability_key

    def rules(self, *rules: AccessRuleClause | _ScopedRuleClauseBuilder) -> AccessPolicyVisibility:
        return AccessPolicyVisibility(
            name=self._name,
            capability_key=self._capability_key,
            rules=_finalize_rule_clauses(rules),
        )


class _PolicyFieldBuilder:
    def __init__(self, *, name: str, capability_key: str | None = None) -> None:
        self._name = name
        self._capability_key = capability_key

    def rules(self, *rules: AccessRuleClause | _ScopedRuleClauseBuilder) -> AccessPolicyField:
        return AccessPolicyField(
            name=self._name,
            capability_key=self._capability_key,
            rules=_finalize_rule_clauses(rules),
        )


class _PolicyDerivedBuilder:
    def __init__(self, *, name: str, capability_key: str | None = None) -> None:
        self._name = name
        self._capability_key = capability_key

    def rules(self, *rules: AccessRuleClause | _ScopedRuleClauseBuilder) -> AccessPolicyDerived:
        return AccessPolicyDerived(
            name=self._name,
            capability_key=self._capability_key,
            rules=_finalize_rule_clauses(rules),
        )


def _finalize_rule_clauses(
    rules: tuple[AccessRuleClause | _ScopedRuleClauseBuilder, ...],
) -> tuple[AccessRuleClause, ...]:
    finalized: list[AccessRuleClause] = []
    for rule in rules:
        if isinstance(rule, _ScopedRuleClauseBuilder):
            finalized.append(rule._clause)
            continue
        finalized.append(rule)
    return tuple(finalized)


allow = _RuleEffectFactory(AccessRuleEffect.ALLOW)
deny = _RuleEffectFactory(AccessRuleEffect.DENY)
advisory = _RuleEffectFactory(AccessRuleEffect.ADVISORY)


def predicate(
    *,
    key: str,
    evaluator: Callable[[AccessFactSnapshot], bool],
    required_fact_kinds: tuple[AccessFactKind, ...] = (),
    reason_codes: tuple[str, ...] = (),
    guard_codes: tuple[str, ...] = (),
    assignment_ids_considered: tuple[str, ...] = (),
    candidate_grants_considered: tuple[str, ...] = (),
) -> AccessPredicateCondition:
    return AccessPredicateCondition(
        key=key,
        evaluator=evaluator,
        required_fact_kinds=required_fact_kinds,
        reason_codes=reason_codes,
        guard_codes=guard_codes,
        assignment_ids_considered=assignment_ids_considered,
        candidate_grants_considered=candidate_grants_considered,
    )


def subject_set(resolver: AccessSubjectSetResolver) -> AccessSubjectSetCondition:
    return AccessSubjectSetCondition(resolver)


def resource(
    *,
    app: str,
    type: str,
    scope: str | AccessPolicyScopeLocator,
    authority_scope: str | None = None,
    parent: str | None = None,
) -> AccessPolicyResource:
    if isinstance(scope, str):
        scope_locator = AccessPolicyScopeLocator(
            scope_kind=str(scope),
            locator=scope,
        )
    else:
        scope_locator = scope
    return AccessPolicyResource(
        app_slug=app,
        resource_type=type,
        scope=scope_locator,
        authority_scope_locator=authority_scope,
        parent_locator=parent,
    )


def action(name: str, *, capability: str) -> _PolicyActionBuilder:
    return _PolicyActionBuilder(name=name, capability_key=capability)


def visibility(name: str, *, capability: str) -> _PolicyVisibilityBuilder:
    return _PolicyVisibilityBuilder(name=name, capability_key=capability)


def field(name: str, *, capability: str | None = None) -> _PolicyFieldBuilder:
    return _PolicyFieldBuilder(name=name, capability_key=capability)


def derived(name: str, *, capability: str | None = None) -> _PolicyDerivedBuilder:
    return _PolicyDerivedBuilder(name=name, capability_key=capability)


__all__ = [
    "action",
    "advisory",
    "allow",
    "deny",
    "derived",
    "field",
    "predicate",
    "resource",
    "subject_set",
    "visibility",
]
