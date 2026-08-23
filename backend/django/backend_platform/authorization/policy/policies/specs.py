from __future__ import annotations

from typing import ClassVar

from backend_platform.authorization.policy.policies.effects import AccessRuleEffect
from backend_platform.authorization.policy.policies.scopes import AccessPolicyScopeLocator
from backend_platform.contracts import StrictContract


class AccessRuleClause(StrictContract):
    effect: AccessRuleEffect
    condition: object
    scope_resolver: object | None = None


class AccessPolicyResource(StrictContract):
    app_slug: str
    resource_type: str
    scope: AccessPolicyScopeLocator
    authority_scope_locator: str | None = None
    parent_locator: str | None = None


class AccessPolicyAction(StrictContract):
    name: str
    capability_key: str
    rules: tuple[AccessRuleClause, ...] = ()
    policy_owner: type[AccessPolicy] | None = None


class AccessPolicyVisibility(StrictContract):
    name: str
    capability_key: str
    rules: tuple[AccessRuleClause, ...] = ()
    policy_owner: type[AccessPolicy] | None = None


class AccessPolicyField(StrictContract):
    name: str
    capability_key: str | None = None
    rules: tuple[AccessRuleClause, ...] = ()
    policy_owner: type[AccessPolicy] | None = None


class AccessPolicyDerived(StrictContract):
    name: str
    capability_key: str | None = None
    rules: tuple[AccessRuleClause, ...] = ()
    policy_owner: type[AccessPolicy] | None = None


class AccessPolicy:
    resource_spec: ClassVar[AccessPolicyResource | None] = None
    fact_set: ClassVar[type[object] | None] = None
    actions: ClassVar[tuple[AccessPolicyAction, ...]] = ()
    visibilities: ClassVar[tuple[AccessPolicyVisibility, ...]] = ()
    fields: ClassVar[tuple[AccessPolicyField, ...]] = ()
    derived: ClassVar[tuple[AccessPolicyDerived, ...]] = ()

    @classmethod
    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if cls is AccessPolicy:
            return
        cls.resource_spec = None
        cls.fact_set = None
        cls.actions = ()
        cls.visibilities = ()
        cls.fields = ()
        cls.derived = ()
        from backend_platform.authorization.policy.policies.registry import access_policy_registry

        access_policy_registry.register(cls)

    @classmethod
    def use_facts(cls, fact_set: type[object]) -> None:
        cls.fact_set = fact_set

    @classmethod
    def declare_resource(cls, resource_spec: AccessPolicyResource) -> None:
        cls.resource_spec = resource_spec

    @classmethod
    def declare_action(cls, action_spec: AccessPolicyAction) -> None:
        cls.actions = cls.actions + (action_spec.model_copy(update={"policy_owner": cls}),)

    @classmethod
    def declare_visibility(cls, visibility_spec: AccessPolicyVisibility) -> None:
        cls.visibilities = cls.visibilities + (
            visibility_spec.model_copy(update={"policy_owner": cls}),
        )

    @classmethod
    def declare_field(cls, field_spec: AccessPolicyField) -> None:
        cls.fields = cls.fields + (field_spec.model_copy(update={"policy_owner": cls}),)

    @classmethod
    def declare_derived(cls, derived_spec: AccessPolicyDerived) -> None:
        cls.derived = cls.derived + (derived_spec.model_copy(update={"policy_owner": cls}),)

    @classmethod
    def declared_capability_keys(cls) -> tuple[str, ...]:
        keys: list[str] = []
        keys.extend(spec.capability_key for spec in cls.actions)
        keys.extend(spec.capability_key for spec in cls.visibilities)
        keys.extend(spec.capability_key for spec in cls.fields if spec.capability_key is not None)
        keys.extend(spec.capability_key for spec in cls.derived if spec.capability_key is not None)
        return tuple(keys)

    @classmethod
    def action_named(cls, name: str) -> AccessPolicyAction:
        for action_spec in cls.actions:
            if action_spec.name == name:
                return action_spec
        raise KeyError(f"{cls.__name__} does not declare action {name!r}.")

    @classmethod
    def visibility_named(cls, name: str) -> AccessPolicyVisibility:
        for visibility_spec in cls.visibilities:
            if visibility_spec.name == name:
                return visibility_spec
        raise KeyError(f"{cls.__name__} does not declare visibility {name!r}.")

    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        from backend_platform.authorization.policy.policies.validation import validate_access_policy

        return validate_access_policy(cls)


__all__ = [
    "AccessPolicy",
    "AccessPolicyAction",
    "AccessPolicyDerived",
    "AccessPolicyField",
    "AccessPolicyResource",
    "AccessPolicyVisibility",
    "AccessRuleClause",
]
