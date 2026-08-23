from __future__ import annotations

from typing import Any

from backend_platform.authorization.policy.facts import AccessFactKind, AccessFactSet
from backend_platform.authorization.policy.policies.specs import AccessPolicy, AccessPolicyResource


def validate_access_policy(policy: type[AccessPolicy]) -> tuple[dict[str, object], ...]:
    errors: list[dict[str, object]] = []
    if policy.resource_spec is None:
        errors.append(
            {
                "loc": ("resource",),
                "msg": "Access policy must declare a resource.",
                "type": "missing",
            }
        )
    if policy.fact_set is None:
        errors.append(
            {
                "loc": ("facts",),
                "msg": "Access policy must declare a fact set.",
                "type": "missing",
            }
        )
    elif not issubclass(policy.fact_set, AccessFactSet):
        errors.append(
            {
                "loc": ("facts",),
                "msg": "Access policy fact set must extend AccessFactSet.",
                "type": "invalid",
            }
        )
    errors.extend(_validate_rule_collections(policy))
    return tuple(errors)


def _validate_rule_collections(policy: type[AccessPolicy]) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    if policy.fact_set is None or not hasattr(policy.fact_set, "supported_fact_kinds"):
        supported_fact_kinds: tuple[AccessFactKind, ...] = ()
    else:
        supported_fact_kinds = policy.fact_set.supported_fact_kinds
    errors.extend(
        _validate_named_specs(
            "actions",
            policy.actions,
            supported_fact_kinds=supported_fact_kinds,
            resource_spec=policy.resource_spec,
        )
    )
    errors.extend(
        _validate_named_specs(
            "visibilities",
            policy.visibilities,
            supported_fact_kinds=supported_fact_kinds,
            resource_spec=policy.resource_spec,
        )
    )
    errors.extend(
        _validate_named_specs(
            "fields",
            policy.fields,
            supported_fact_kinds=supported_fact_kinds,
            resource_spec=policy.resource_spec,
        )
    )
    errors.extend(
        _validate_named_specs(
            "derived",
            policy.derived,
            supported_fact_kinds=supported_fact_kinds,
            resource_spec=policy.resource_spec,
        )
    )
    return errors


def _validate_named_specs(
    collection_name: str,
    specs: tuple[Any, ...],
    *,
    supported_fact_kinds: tuple[AccessFactKind, ...],
    resource_spec: AccessPolicyResource | None,
) -> list[dict[str, object]]:
    errors: list[dict[str, object]] = []
    seen_names: set[str] = set()
    supported_fact_kind_set = set(supported_fact_kinds)
    for spec in specs:
        if spec.name in seen_names:
            errors.append(
                {
                    "loc": (collection_name, spec.name),
                    "msg": f"Duplicate access policy declaration '{spec.name}'.",
                    "type": "duplicate",
                }
            )
        seen_names.add(spec.name)
        if resource_spec is not None and spec.capability_key is not None:
            errors.extend(
                _validate_capability_scope_compatibility(
                    spec.capability_key,
                    resource_spec=resource_spec,
                    loc=(collection_name, spec.name),
                )
            )
        for index, rule in enumerate(spec.rules):
            if not hasattr(rule.condition, "evaluate") or not hasattr(
                rule.condition,
                "required_fact_kinds",
            ):
                errors.append(
                    {
                        "loc": (collection_name, spec.name, "rules", index),
                        "msg": "Access rule conditions must implement the AccessCondition contract.",
                        "type": "invalid_condition",
                    }
                )
                continue
            missing_fact_kinds = tuple(
                fact_kind.value
                for fact_kind in getattr(rule.condition, "required_fact_kinds", ())
                if fact_kind not in supported_fact_kind_set
            )
            if missing_fact_kinds:
                errors.append(
                    {
                        "loc": (collection_name, spec.name, "rules", index),
                        "msg": "Access policy rule requires unsupported fact kinds: "
                        + ", ".join(missing_fact_kinds),
                        "type": "missing_fact_kind",
                    }
                )
    return errors


def _validate_capability_scope_compatibility(
    capability_key: str,
    *,
    resource_spec: AccessPolicyResource,
    loc: tuple[str, ...],
) -> list[dict[str, object]]:
    from backend_platform.authorization.policy.capabilities import capability_registry

    errors: list[dict[str, object]] = []
    if not capability_registry.contains(capability_key):
        return errors
    capability = capability_registry.resolve(capability_key)
    if resource_spec.scope.scope_kind not in capability.scope_kinds:
        errors.append(
            {
                "loc": loc,
                "msg": f"Capability '{capability_key}' does not support policy resource scope '{resource_spec.scope.scope_kind}'.",
                "type": "scope_mismatch",
            }
        )
    return errors


__all__ = ["validate_access_policy"]
