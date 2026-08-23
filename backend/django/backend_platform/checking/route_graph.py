"""Route graph collection for direct Django route checks."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from backend_platform.api.route_definitions import RouteDefinition
from backend_platform.api.routing import build_route_definition

from .common import build_module_index, iter_app_configs
from .route_ast import RouterNode, router_nodes_in_file


def iter_route_definitions_for_apps(
    app_configs: Sequence[object] | None,
) -> tuple[RouteDefinition, ...]:
    module_index = build_module_index(tuple(iter_app_configs(app_configs)))
    router_graph = build_router_graph(module_index)
    emitted: set[tuple[str, str, str, int]] = set()
    routes: list[RouteDefinition] = []
    for node_key in sorted(router_graph):
        routes.extend(
            collect_router_routes(
                node_key,
                router_graph,
                module_index,
                prefix="",
                emitted=emitted,
                visiting=set(),
            )
        )
    return tuple(routes)


def build_router_graph(module_index: dict[str, Path]) -> dict[tuple[str, str], RouterNode]:
    graph: dict[tuple[str, str], RouterNode] = {}
    for module_name, file_path in module_index.items():
        for node in router_nodes_in_file(file_path, module_name=module_name):
            graph[(module_name, node.variable_name)] = node
    return graph


def collect_router_routes(
    node_key: tuple[str, str],
    router_graph: dict[tuple[str, str], RouterNode],
    module_index: dict[str, Path],
    *,
    prefix: str,
    emitted: set[tuple[str, str, str, int]],
    visiting: set[tuple[str, str]],
) -> tuple[RouteDefinition, ...]:
    if node_key in visiting:
        return ()
    node = router_graph.get(node_key)
    if node is None:
        return ()
    next_visiting = {*visiting, node_key}
    routes: list[RouteDefinition] = []
    for observed_route in node.routes:
        route = observed_route.definition
        final_route = build_route_definition(
            method=route.method,
            path=join_route_paths(prefix, route.path),
            file_path=route.file_path,
            line_number=route.line_number,
        )
        route_id = (
            final_route.method,
            final_route.path,
            final_route.file_path,
            final_route.line_number,
        )
        if route_id not in emitted:
            emitted.add(route_id)
            routes.append(final_route)
    for child_prefix, child_module_name, child_variable_name in node.children:
        if child_module_name not in module_index:
            continue
        routes.extend(
            collect_router_routes(
                (child_module_name, child_variable_name),
                router_graph,
                module_index,
                prefix=join_route_paths(prefix, child_prefix),
                emitted=emitted,
                visiting=next_visiting,
            )
        )
    return tuple(routes)


def join_route_paths(prefix: str, path: str) -> str:
    prefix_value = prefix.strip()
    path_value = path.strip()
    if not prefix_value:
        return path_value or "/"
    if not path_value:
        return prefix_value
    return f"{prefix_value.rstrip('/')}/{path_value.lstrip('/')}"
