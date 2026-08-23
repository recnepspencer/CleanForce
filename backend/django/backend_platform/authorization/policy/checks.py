from __future__ import annotations

from django.core.checks import Error, Tags, register


@register(Tags.compatibility)
def check_access_policy_declarations(
    app_configs: list[object] | None = None,
    **kwargs: object,
) -> list[Error]:
    from backend_platform.authorization.policy.bootstrap import (
        ensure_global_access_capabilities_loaded,
        load_declared_access_policy_modules,
    )
    from backend_platform.authorization.policy.capabilities import capability_registry
    from backend_platform.authorization.policy.policies.registry import access_policy_registry

    errors: list[Error] = []
    ensure_global_access_capabilities_loaded()
    for module_name, exc in load_declared_access_policy_modules():
        errors.append(
            Error(
                f"Access policy module '{module_name}' could not be imported during startup checks.",
                hint=str(exc),
                obj=module_name,
                id="backend_platform.E042",
            )
        )
    for policy_type in access_policy_registry.all():
        declaration_errors = policy_type.validate_declaration()
        for declaration_error in declaration_errors:
            errors.append(
                Error(
                    f"Access policy '{policy_type.__module__}.{policy_type.__name__}' declares invalid access semantics.",
                    hint=str(declaration_error.get("msg", "Resolve the access declaration error.")),
                    obj=policy_type,
                    id="backend_platform.E040",
                )
            )
        for capability_key in policy_type.declared_capability_keys():
            if not capability_registry.contains(capability_key):
                errors.append(
                    Error(
                        f"Access policy '{policy_type.__module__}.{policy_type.__name__}' references unknown capability '{capability_key}'.",
                        hint="Register the capability in the global access catalog before startup checks run.",
                        obj=policy_type,
                        id="backend_platform.E041",
                    )
                )
    return errors


__all__ = ["check_access_policy_declarations"]
