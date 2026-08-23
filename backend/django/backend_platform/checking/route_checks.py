"""Direct startup checks for route bootstrap and route declarations."""

from __future__ import annotations

import importlib
from collections.abc import Sequence
from typing import Any

from django.core.checks import Error, Tags, register

from backend_platform.api.requests import RequestEndpointContract
from backend_platform.api.routing import (
    build_route_manifest,
    collect_declared_routes,
    detect_route_conflicts,
    validate_route_manifest,
)
from backend_platform.requests import RequestOperationKind

from .common import build_module_index, iter_app_configs
from .dependencies import is_governed_query_request_type
from .route_graph import iter_route_definitions_for_apps


@register(Tags.compatibility)
def check_route_module_bootstrap(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    module_index = build_module_index(tuple(iter_app_configs(app_configs)))
    for module_name in sorted(name for name in module_index if name.endswith(".api")):
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            errors.append(
                Error(
                    f"Route module '{module_name}' could not be imported during route bootstrap checks.",
                    hint=str(exc),
                    obj=module_name,
                    id="backend_platform.E033",
                )
            )
            continue
        for name, value in vars(module).items():
            if name not in {"router", "api"} or not hasattr(value, "urls"):
                continue
            try:
                _ = value.urls
            except Exception as exc:
                errors.append(
                    Error(
                        f"Route object '{module_name}.{name}' could not materialize urls during route bootstrap checks.",
                        hint=str(exc),
                        obj=f"{module_name}.{name}",
                        id="backend_platform.E034",
                    )
                )
    return errors


@register(Tags.compatibility)
def check_request_endpoint_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    module_index = build_module_index(tuple(iter_app_configs(app_configs)))
    for module_name in sorted(name for name in module_index if name.endswith(".api")):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue
        for value in vars(module).values():
            if _is_route_container(value):
                errors.extend(request_endpoint_declaration_errors_for_router(value))
    return errors


@register(Tags.compatibility)
def check_root_url_bootstrap(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    if app_configs is not None:
        return []
    from django.conf import settings

    root_urlconf = getattr(settings, "ROOT_URLCONF", None)
    if not isinstance(root_urlconf, str) or not root_urlconf:
        return [
            Error("ROOT_URLCONF is required for platform route checks.", id="backend_platform.E035")
        ]
    try:
        urls_module = importlib.import_module(root_urlconf)
        _ = urls_module.urlpatterns
        api = getattr(urls_module, "api", None)
        if api is not None and hasattr(api, "urls"):
            _ = api.urls
    except Exception as exc:
        return [
            Error(
                f"Root URL bootstrap failed while importing {root_urlconf}.",
                hint=str(exc),
                obj=root_urlconf,
                id="backend_platform.E035",
            )
        ]
    return []


@register(Tags.compatibility)
def check_compiled_route_graph(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    if app_configs is not None:
        return []
    from django.conf import settings

    root_urlconf = getattr(settings, "ROOT_URLCONF", None)
    if not isinstance(root_urlconf, str) or not root_urlconf:
        return [
            Error("ROOT_URLCONF is required for platform route checks.", id="backend_platform.E036")
        ]
    try:
        urls_module = importlib.import_module(root_urlconf)
        api = getattr(urls_module, "api", None)
        if api is None:
            return []
        manifest = build_route_manifest(api)
        validate_route_manifest(manifest)
    except Exception as exc:
        return [
            Error(
                "Compiled route graph could not be validated.",
                hint=str(exc),
                obj=f"{root_urlconf}.api",
                id="backend_platform.E036",
            )
        ]
    return []


@register(Tags.compatibility)
def check_route_declaration_collisions(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    for conflict in detect_route_conflicts(iter_route_definitions_for_apps(app_configs)):
        left = conflict.left
        right = conflict.right
        if conflict.kind == "duplicate":
            errors.append(
                Error(
                    f"Duplicate {left.method} route path '{left.path}' detected.",
                    hint=f"Routes are declared in '{left.file_path}:{left.line_number}' and '{right.file_path}:{right.line_number}'.",
                    obj=left.file_path,
                    id="backend_platform.E020",
                )
            )
            continue
        errors.append(
            Error(
                f"Ambiguous {left.method} route shapes overlap for path family '{left.path}' / '{right.path}'.",
                hint="Normal route correctness must not depend on declaration order. "
                f"Resolve overlap between '{left.file_path}:{left.line_number}' and '{right.file_path}:{right.line_number}'.",
                obj=left.file_path,
                id="backend_platform.E021",
            )
        )
    return errors


def request_endpoint_declaration_errors_for_router(router: Any) -> list[Error]:
    errors: list[Error] = []
    for declaration in collect_declared_routes(router):
        contract = getattr(declaration.controller, "__request_endpoint_contract__", None)
        if not isinstance(contract, RequestEndpointContract):
            continue
        request_type = contract.request_type
        if (
            request_type.declared_operation_kind() == RequestOperationKind.MUTATION
            and request_type.declared_access_action() is None
        ):
            errors.append(
                Error(
                    f"Mutation request endpoint '{declaration.method} {declaration.normalized_path}' must declare an access_action on its request type.",
                    hint="Use a mutation request kit that declares operation_kind, and bind an AccessPolicyAction on the request class.",
                    obj=contract.controller_name,
                    id="backend_platform.E045",
                )
            )
        if (
            request_type.declared_operation_kind() == RequestOperationKind.QUERY
            and is_governed_query_request_type(request_type)
            and request_type.declared_access_action() is None
            and request_type.declared_access_visibility() is None
        ):
            errors.append(
                Error(
                    f"Governed query request endpoint '{declaration.method} {declaration.normalized_path}' must declare an access_action or access_visibility on its request type.",
                    hint="Use a governed query request kit that declares operation_kind and bind exactly one AccessPolicyAction or AccessPolicyVisibility on the request class.",
                    obj=contract.controller_name,
                    id="backend_platform.E051",
                )
            )
    return errors


def _is_route_container(value: object) -> bool:
    return (
        hasattr(value, "add_router")
        and any(
            hasattr(value, method_name) for method_name in {"get", "post", "put", "patch", "delete"}
        )
    ) or hasattr(value, "urls")
