"""Direct startup checks for providers, request contracts, and resources."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from django.core.checks import Error, Tags, register
from django.utils.module_loading import import_string

from backend_platform.api.model_binding import (
    RouteModelBindingStep,
    RoutePathBinding,
    RouteValueBindingStep,
    model_binder_registry,
)
from backend_platform.providers import PlatformProviderBase
from backend_platform.resources import ResourceContract

from .common import (
    iter_app_configs,
    iter_request_contract_subclasses,
    iter_resource_contract_subclasses,
)


@register(Tags.compatibility)
def check_platform_provider_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    provider_keys: dict[str, str] = {}
    for app_config in iter_app_configs(app_configs):
        provider_path = getattr(app_config, "platform_provider", None)
        if provider_path is None:
            continue
        try:
            provider_type = import_string(provider_path)
        except Exception as exc:
            errors.append(
                Error(
                    f"Could not import declared platform provider '{provider_path}'.",
                    hint=str(exc),
                    obj=app_config.name,
                    id="backend_platform.E001",
                )
            )
            continue
        if not isinstance(provider_type, type):
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must resolve to a provider class.",
                    obj=app_config.name,
                    id="backend_platform.E004",
                )
            )
            continue
        if not issubclass(provider_type, PlatformProviderBase):
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must extend PlatformProviderBase.",
                    obj=app_config.name,
                    id="backend_platform.E005",
                )
            )
            continue
        contract = getattr(provider_type, "contract", None)
        key = getattr(contract, "key", None)
        if not isinstance(key, str) or not key:
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must expose a contract key.",
                    obj=app_config.name,
                    id="backend_platform.E002",
                )
            )
            continue
        order = getattr(contract, "order", None)
        if not isinstance(order, int):
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must expose an integer contract order.",
                    obj=app_config.name,
                    id="backend_platform.E006",
                )
            )
            continue
        dependencies = getattr(contract, "dependencies", ())
        if not isinstance(dependencies, tuple) or not all(
            isinstance(dependency, str) and dependency for dependency in dependencies
        ):
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must expose tuple[str, ...] dependencies.",
                    obj=app_config.name,
                    id="backend_platform.E007",
                )
            )
            continue
        if key in dependencies:
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' may not depend on itself.",
                    obj=app_config.name,
                    id="backend_platform.E008",
                )
            )
            continue
        try:
            provider_type()
        except Exception as exc:
            errors.append(
                Error(
                    f"Declared platform provider '{provider_path}' must be instantiable without arguments.",
                    hint=str(exc),
                    obj=app_config.name,
                    id="backend_platform.E009",
                )
            )
            continue
        previous_owner = provider_keys.get(key)
        if previous_owner is not None and previous_owner != provider_path:
            errors.append(
                Error(
                    f"Platform provider key '{key}' is declared by multiple providers.",
                    hint=f"Providers: '{previous_owner}' and '{provider_path}'.",
                    obj=app_config.name,
                    id="backend_platform.E003",
                )
            )
            continue
        provider_keys[key] = provider_path
    return errors


@register(Tags.compatibility)
def check_request_contract_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    for request_type in iter_request_contract_subclasses():
        for declaration_error in request_type.validate_declaration():
            error_id = declaration_error.get("code", "backend_platform.E016")
            errors.append(
                Error(
                    f"Request '{request_type.__module__}.{request_type.__name__}' declares invalid request semantics.",
                    hint=str(declaration_error.get("msg", "Resolve the declaration error.")),
                    obj=request_type,
                    id=str(error_id),
                )
            )
        path_binding = request_type.declared_path_binding()
        if path_binding is None:
            continue
        if not isinstance(path_binding, RoutePathBinding):
            errors.append(
                Error(
                    f"Request '{request_type.__module__}.{request_type.__name__}' declares an invalid path_binding.",
                    hint="Use backend_platform.api.route_path_binding(...).",
                    obj=request_type,
                    id="backend_platform.E010",
                )
            )
            continue
        if not getattr(request_type, "requires_path", False):
            errors.append(
                Error(
                    f"Request '{request_type.__module__}.{request_type.__name__}' declares path_binding but does not require path.",
                    obj=request_type,
                    id="backend_platform.E011",
                )
            )
        if not path_binding.steps:
            errors.append(
                Error(
                    f"Request '{request_type.__module__}.{request_type.__name__}' declares an empty path_binding.",
                    obj=request_type,
                    id="backend_platform.E012",
                )
            )
            continue
        seen_outputs: set[str] = set()
        for step in path_binding.steps:
            if not isinstance(step, (RouteModelBindingStep, RouteValueBindingStep)):
                errors.append(
                    Error(
                        f"Request '{request_type.__module__}.{request_type.__name__}' declares an unsupported route binding step.",
                        obj=request_type,
                        id="backend_platform.E015",
                    )
                )
                continue
            if step.output_name in seen_outputs:
                errors.append(
                    Error(
                        f"Request '{request_type.__module__}.{request_type.__name__}' declares duplicate path binding output '{step.output_name}'.",
                        obj=request_type,
                        id="backend_platform.E013",
                    )
                )
            if isinstance(step, RouteModelBindingStep):
                if not model_binder_registry.contains(step.binder_key):
                    errors.append(
                        Error(
                            f"Request '{request_type.__module__}.{request_type.__name__}' references unknown binder '{step.binder_key}'.",
                            hint="Declare the binder through a platform provider before startup checks run.",
                            obj=request_type,
                            id="backend_platform.E017",
                        )
                    )
                else:
                    binder = model_binder_registry.resolve(step.binder_key)
                    if binder.contract.path_param != step.route_param:
                        errors.append(
                            Error(
                                f"Request '{request_type.__module__}.{request_type.__name__}' declares route param '{step.route_param}' but binder '{step.binder_key}' expects '{binder.contract.path_param}'.",
                                obj=request_type,
                                id="backend_platform.E018",
                            )
                        )
                for _scope_key, source_name in step.scope_from:
                    if source_name not in seen_outputs:
                        errors.append(
                            Error(
                                f"Request '{request_type.__module__}.{request_type.__name__}' references unresolved binding source '{source_name}'.",
                                hint="Scoped bindings may only depend on outputs from earlier binding steps.",
                                obj=request_type,
                                id="backend_platform.E014",
                            )
                        )
            seen_outputs.add(step.output_name)
    return errors


@register(Tags.compatibility)
def check_resource_contract_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    for resource_type in iter_resource_contract_subclasses():
        declaring_type = next(
            (
                base
                for base in resource_type.__mro__
                if "from_source" in getattr(base, "__dict__", {})
            ),
            None,
        )
        if declaring_type is ResourceContract:
            errors.append(
                Error(
                    f"Resource '{resource_type.__module__}.{resource_type.__name__}' must implement from_source().",
                    obj=resource_type,
                    id="backend_platform.E022",
                )
            )
        try:
            resource_type.declared_resource_key()
        except Exception as exc:
            errors.append(
                Error(
                    f"Resource '{resource_type.__module__}.{resource_type.__name__}' must declare a canonical resource_key.",
                    hint=str(exc),
                    obj=resource_type,
                    id="backend_platform.E023",
                )
            )
    return errors
