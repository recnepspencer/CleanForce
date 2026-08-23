"""AST observations used by the direct route checks."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from backend_platform.api.route_definitions import HttpMethod, RouteDefinition
from backend_platform.api.routing import build_route_definition

_ROUTE_DECORATOR_METHODS: dict[str, HttpMethod] = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
}
_DECLARED_ROUTE_HELPER_NAMES = {
    "define_form_request_endpoint",
    "define_http_endpoint",
    "define_request_collection_endpoint",
    "define_request_resource_endpoint",
    "define_resource_endpoint",
}


class RouterNode:
    def __init__(self, *, module_name: str, variable_name: str) -> None:
        self.module_name = module_name
        self.variable_name = variable_name
        self.routes: list[ObservedRoute] = []
        self.children: list[tuple[str, str, str]] = []


@dataclass(frozen=True, slots=True)
class ObservedRoute:
    definition: RouteDefinition
    source_kind: Literal["declared", "raw"]


def router_nodes_in_file(file_path: Path, *, module_name: str) -> tuple[RouterNode, ...]:
    try:
        source = file_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(file_path))
    except (OSError, SyntaxError):
        return ()
    imported_routers = router_import_aliases(tree, module_name=module_name)
    declared_route_helpers = declared_route_helper_aliases(tree, module_name=module_name)
    nodes = {
        router_name: RouterNode(module_name=module_name, variable_name=router_name)
        for router_name in router_variable_names(tree)
    }
    if not nodes:
        return ()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                observed_route = raw_route_from_decorator(
                    decorator, file_path=file_path, line_number=node.lineno
                )
                if observed_route is None:
                    continue
                route_target_name, route_definition = observed_route
                if route_target_name in nodes:
                    nodes[route_target_name].routes.append(route_definition)
            continue
        if isinstance(node, ast.Expr):
            call = node.value
            if not isinstance(call, ast.Call):
                continue
            declared_route = declared_route_from_helper_call(
                call,
                helper_aliases=declared_route_helpers,
                file_path=file_path,
            )
            if declared_route is not None:
                route_target_name, route_definition = declared_route
                if route_target_name in nodes:
                    nodes[route_target_name].routes.append(route_definition)
                continue
            registered_route = registered_route_from_call(call, file_path=file_path)
            if registered_route is None:
                continue
            route_target_name, route_definition = registered_route
            if route_target_name in nodes:
                nodes[route_target_name].routes.append(route_definition)
            continue
        if not isinstance(node, ast.Call):
            continue
        add_router_target_name = add_router_target(node)
        if add_router_target_name is None or add_router_target_name not in nodes:
            continue
        add_router_prefix_value = add_router_prefix(node)
        add_router_alias_value = add_router_alias(node)
        if add_router_prefix_value is None or add_router_alias_value is None:
            continue
        imported_router = imported_routers.get(add_router_alias_value)
        if imported_router is not None:
            nodes[add_router_target_name].children.append(
                (
                    add_router_prefix_value,
                    imported_router[0],
                    imported_router[1],
                )
            )
    return tuple(nodes.values())


def registered_route_from_call(
    call: ast.Call,
    *,
    file_path: Path,
) -> tuple[str, ObservedRoute] | None:
    decorator_call = call.func
    if not isinstance(decorator_call, ast.Call):
        return None
    route_target_name = route_target_name_from_node(decorator_call)
    method = route_method_for_node(decorator_call)
    route_path = route_path_from_node(decorator_call)
    if route_target_name is None or method is None or route_path is None:
        return None
    return (
        route_target_name,
        ObservedRoute(
            definition=build_route_definition(
                method=method,
                path=route_path,
                file_path=str(file_path),
                line_number=call.lineno,
            ),
            source_kind="raw",
        ),
    )


def raw_route_from_decorator(
    decorator: ast.expr,
    *,
    file_path: Path,
    line_number: int,
) -> tuple[str, ObservedRoute] | None:
    route_target_name = route_target_name_from_node(decorator)
    method = route_method_for_node(decorator)
    route_path = route_path_from_node(decorator)
    if route_target_name is None or method is None or route_path is None:
        return None
    return (
        route_target_name,
        ObservedRoute(
            definition=build_route_definition(
                method=method,
                path=route_path,
                file_path=str(file_path),
                line_number=line_number,
            ),
            source_kind="raw",
        ),
    )


def router_import_aliases(tree: ast.AST, *, module_name: str) -> dict[str, tuple[str, str]]:
    aliases: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        resolved_module = resolve_imported_module(module_name, node)
        if resolved_module is None:
            continue
        for alias in node.names:
            aliases[alias.asname or alias.name] = (resolved_module, alias.name)
    return aliases


def declared_route_helper_aliases(tree: ast.AST, *, module_name: str) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        resolved_module = resolve_imported_module(module_name, node)
        if resolved_module is None or not resolved_module.startswith("backend_platform.api"):
            continue
        for alias in node.names:
            if alias.name in _DECLARED_ROUTE_HELPER_NAMES:
                aliases[alias.asname or alias.name] = alias.name
    return aliases


def router_variable_names(tree: ast.AST) -> tuple[str, ...]:
    router_names: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        if not isinstance(node.targets[0], ast.Name) or not isinstance(node.value, ast.Call):
            continue
        callee = node.value.func
        if isinstance(callee, ast.Name) and callee.id in {"Router", "NinjaAPI", "create_api"}:
            router_names.add(node.targets[0].id)
    return tuple(sorted(router_names))


def route_target_name_from_node(node: ast.expr) -> str | None:
    metadata = route_call_metadata(node)
    return metadata[0] if metadata is not None else None


def add_router_target(node: ast.Call) -> str | None:
    target = node.func
    if not isinstance(target, ast.Attribute) or target.attr != "add_router":
        return None
    return target.value.id if isinstance(target.value, ast.Name) else None


def add_router_prefix(node: ast.Call) -> str | None:
    if not node.args or not isinstance(node.args[0], ast.Constant):
        return None
    return node.args[0].value if isinstance(node.args[0].value, str) else None


def add_router_alias(node: ast.Call) -> str | None:
    if len(node.args) < 2 or not isinstance(node.args[1], ast.Name):
        return None
    return node.args[1].id


def resolve_imported_module(module_name: str, node: ast.ImportFrom) -> str | None:
    if node.module is None and node.level == 0:
        return None
    if node.level == 0:
        return node.module
    parent_parts = module_name.split(".")
    if len(parent_parts) < node.level:
        return None
    base_parts = parent_parts[: -node.level]
    if node.module:
        base_parts.extend(node.module.split("."))
    return ".".join(base_parts)


def route_method_for_node(node: ast.expr) -> HttpMethod | None:
    metadata = route_call_metadata(node)
    return _ROUTE_DECORATOR_METHODS.get(metadata[1]) if metadata is not None else None


def declared_route_from_helper_call(
    call: ast.Call,
    *,
    helper_aliases: dict[str, str],
    file_path: Path,
) -> tuple[str, ObservedRoute] | None:
    if not isinstance(call.func, ast.Name) or call.func.id not in helper_aliases:
        return None
    router_name = declared_route_helper_router_name(call)
    method = declared_route_helper_string_arg(call, "method")
    path = declared_route_helper_string_arg(call, "path")
    if router_name is None or method is None or path is None:
        return None
    return (
        router_name,
        ObservedRoute(
            definition=build_route_definition(
                method=cast(HttpMethod, method.upper()),
                path=path,
                file_path=str(file_path),
                line_number=call.lineno,
            ),
            source_kind="declared",
        ),
    )


def declared_route_helper_router_name(call: ast.Call) -> str | None:
    if call.args and isinstance(call.args[0], ast.Name):
        return call.args[0].id
    for keyword in call.keywords:
        if keyword.arg == "router" and isinstance(keyword.value, ast.Name):
            return keyword.value.id
    return None


def declared_route_helper_string_arg(call: ast.Call, name: str) -> str | None:
    for keyword in call.keywords:
        if keyword.arg != name:
            continue
        if isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str):
            return keyword.value.value
        return None
    return None


def route_call_metadata(node: ast.expr) -> tuple[str, str] | None:
    if not isinstance(node, ast.Call):
        return None
    target = node.func
    if isinstance(target, ast.Call):
        target = target.func
    if not isinstance(target, ast.Attribute) or not isinstance(target.value, ast.Name):
        return None
    return target.value.id, target.attr


def route_path_from_node(node: ast.expr) -> str | None:
    if not isinstance(node, ast.Call) or not node.args:
        return None
    first_arg = node.args[0]
    if not isinstance(first_arg, ast.Constant) or not isinstance(first_arg.value, str):
        return None
    return first_arg.value
