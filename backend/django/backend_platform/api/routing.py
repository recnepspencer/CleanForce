from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from backend_platform.api.controller_analysis import resolve_controller_resource_type
from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.ninja_adapter import (
    bound_router_path_operations,
    bound_routers,
    install_url_builder,
    top_level_router_registrations,
)
from backend_platform.api.route_declarations import (
    RouteDeclaration,
    collect_declared_routes_with_prefix,
    compile_router_tree,
    declare_route,
    declared_routes,
)
from backend_platform.api.route_declarations import (
    collect_declared_routes as collect_declared_routes,
)
from backend_platform.api.route_declarations import (
    compile_router_declarations as compile_router_declarations,
)
from backend_platform.api.route_definitions import HttpMethod as HttpMethod
from backend_platform.api.route_definitions import (
    RouteConflict,
    RouteDefinition,
    RouteSegment,
    build_route_definition,
    classify_route_conflict,
    detect_route_conflicts,
    join_route_paths,
    normalize_route_path,
    parse_route_segments,
)

if TYPE_CHECKING:
    from ninja.main import BoundRouter, NinjaAPI
    from ninja.operation import Operation
    from ninja.router import PathView


_COMPILER_INSTALLED_ATTR = "__platform_route_graph_compiler_installed__"
_ORIGINAL_GET_URLS_ATTR = "__platform_original_get_urls__"


@dataclass(frozen=True, slots=True)
class CompiledRouteEntry:
    route: RouteDefinition
    path_view: PathView
    operation: Operation
    router: BoundRouter


@dataclass(frozen=True, slots=True)
class CompiledRoutePath:
    route: RouteDefinition
    entries: tuple[CompiledRouteEntry, ...]


@dataclass(frozen=True, slots=True)
class RouteManifest:
    declarations: tuple[RouteDeclaration, ...]
    compiled_paths: tuple[CompiledRoutePath, ...]
    conflicts: tuple[RouteConflict, ...]

    @property
    def declared_routes(self) -> tuple[RouteDefinition, ...]:
        return tuple(declaration.definition for declaration in self.declarations)

    @property
    def compiled_entries(self) -> tuple[CompiledRouteEntry, ...]:
        return tuple(
            entry for compiled_path in self.compiled_paths for entry in compiled_path.entries
        )


def install_route_graph_compiler(api: NinjaAPI) -> NinjaAPI:
    if getattr(api, _COMPILER_INSTALLED_ATTR, False):
        return api
    setattr(api, _COMPILER_INSTALLED_ATTR, True)
    original_get_urls = api._get_urls
    setattr(api, _ORIGINAL_GET_URLS_ATTR, original_get_urls)
    install_url_builder(api, _build_compiled_urls)
    return api


def collect_compiled_route_entries(api: NinjaAPI) -> tuple[CompiledRouteEntry, ...]:
    for _prefix, router, _rest in top_level_router_registrations(api):
        compile_router_tree(router)
    entries: list[CompiledRouteEntry] = []
    for bound_router in bound_routers(api):
        prefix = normalize_route_path(f"/{bound_router.prefix}") if bound_router.prefix else "/"
        for path, path_view in bound_router_path_operations(bound_router):
            full_path = join_route_paths(prefix, path)
            for operation in path_view.operations:
                for method in operation.methods:
                    entries.append(
                        CompiledRouteEntry(
                            route=build_route_definition(
                                method=method,
                                path=full_path,
                                file_path=operation.view_func.__module__,
                                line_number=getattr(
                                    operation.view_func, "__code__", None
                                ).co_firstlineno
                                if getattr(operation.view_func, "__code__", None) is not None
                                else 0,
                            ),
                            path_view=path_view,
                            operation=operation,
                            router=bound_router,
                        )
                    )
    return tuple(entries)


def build_route_manifest(api: NinjaAPI) -> RouteManifest:
    declarations: list[RouteDeclaration] = []
    for prefix, router, _rest in top_level_router_registrations(api):
        root_prefix = normalize_route_path(f"/{prefix}") if prefix else "/"
        declarations.extend(
            collect_declared_routes_with_prefix(
                router,
                prefix=root_prefix,
            )
        )

    entries = collect_compiled_route_entries(api)
    compiled_paths = _compiled_paths_from_entries(entries)
    conflicts = detect_route_conflicts(tuple(entry.route for entry in entries))
    return RouteManifest(
        declarations=tuple(declarations),
        compiled_paths=compiled_paths,
        conflicts=conflicts,
    )


def validate_compiled_route_entries(entries: tuple[CompiledRouteEntry, ...]) -> None:
    validate_route_manifest(
        RouteManifest(
            declarations=(),
            compiled_paths=_compiled_paths_from_entries(entries),
            conflicts=detect_route_conflicts(tuple(entry.route for entry in entries)),
        )
    )


def validate_route_manifest(manifest: RouteManifest) -> None:
    _validate_manifest_route_coverage(manifest)
    conflicts = manifest.conflicts
    fatal_conflicts = tuple(
        conflict for conflict in conflicts if conflict.kind in {"duplicate", "same_shape_dynamic"}
    )
    if not fatal_conflicts:
        return
    first_conflict = fatal_conflicts[0]
    raise PlatformDeclarationError(
        "Compiled route graph contains ambiguous route topology.",
        code="route_graph_ambiguous_topology",
        detail={
            "kind": first_conflict.kind,
            "left": {
                "method": first_conflict.left.method,
                "path": first_conflict.left.path,
                "file": first_conflict.left.file_path,
                "line": first_conflict.left.line_number,
            },
            "right": {
                "method": first_conflict.right.method,
                "path": first_conflict.right.path,
                "file": first_conflict.right.file_path,
                "line": first_conflict.right.line_number,
            },
        },
    )


def _validate_manifest_route_coverage(manifest: RouteManifest) -> None:
    declared_routes = manifest.declared_routes
    declared_pairs = {(route.method, route.structural_shape) for route in declared_routes}
    compiled_pairs = {
        (entry.route.method, entry.route.structural_shape) for entry in manifest.compiled_entries
    }
    if missing_pairs := declared_pairs - compiled_pairs:
        method, shape = sorted(missing_pairs)[0]
        missing_route = next(
            route
            for route in declared_routes
            if route.method == method and route.structural_shape == shape
        )
        raise PlatformDeclarationError(
            "Compiled route graph diverged from declared route topology.",
            code="route_graph_manifest_divergence",
            detail={
                "missing_route": {
                    "method": missing_route.method,
                    "path": missing_route.path,
                },
            },
        )

    if undeclared_pairs := compiled_pairs - declared_pairs:
        method, shape = sorted(undeclared_pairs)[0]
        undeclared_entry = next(
            entry
            for entry in manifest.compiled_entries
            if entry.route.method == method and entry.route.structural_shape == shape
        )
        raise PlatformDeclarationError(
            "Executable API routes must be declared through CleanForce endpoint helpers.",
            code="route_graph_undeclared_operation",
            detail={
                "undeclared_route": {
                    "method": undeclared_entry.route.method,
                    "path": undeclared_entry.route.path,
                },
            },
        )


def render_compiled_urlpatterns(api: NinjaAPI) -> list[object]:
    """Render the compiled route graph into Django URL patterns."""

    from django.urls import path as django_path
    from ninja.main import get_openapi_urls, get_root_url
    from ninja.router import PathView
    from ninja.utils import normalize_path as ninja_normalize_path
    from ninja.utils import replace_path_param_notation

    manifest = build_route_manifest(api)
    validate_route_manifest(manifest)

    compiled_patterns: list[object] = list(get_openapi_urls(api))
    for compiled_path in _coalesce_method_disjoint_paths(manifest.compiled_paths):
        route_path = compiled_path.route.path
        bucket = compiled_path.entries
        merged_path_view = PathView()
        emitted_operation_ids: set[int] = set()
        for entry in bucket:
            operation_id = id(entry.operation)
            if operation_id in emitted_operation_ids:
                continue
            emitted_operation_ids.add(operation_id)
            merged_path_view.operations.append(entry.operation)
            if entry.path_view.is_async:
                merged_path_view.is_async = True
            if entry.path_view.url_name is not None:
                merged_path_view.url_name = entry.path_view.url_name

        normalized_path = replace_path_param_notation(route_path).lstrip("/")
        normalized_path = ninja_normalize_path(normalized_path)
        for entry in bucket:
            operation = entry.operation
            url_name = getattr(operation, "url_name", "")
            if not url_name:
                url_name = api.get_operation_url_name(operation, router=entry.router.template)
                if entry.router.url_name_prefix and url_name:
                    url_name = f"{entry.router.url_name_prefix}_{url_name}"
            compiled_patterns.append(
                django_path(normalized_path, merged_path_view.get_view(), name=url_name)
            )

    compiled_patterns.append(get_root_url(api))
    return compiled_patterns


def _coalesce_method_disjoint_paths(
    paths: tuple[CompiledRoutePath, ...],
) -> tuple[CompiledRoutePath, ...]:
    """Share one Django path view when converter variants split HTTP methods."""

    groups: list[tuple[RouteDefinition, list[CompiledRouteEntry], set[str]]] = []
    for path in paths:
        methods = {entry.route.method for entry in path.entries}
        match_index = next(
            (
                index
                for index, group in enumerate(groups)
                if methods.isdisjoint(group[2])
                and _method_dispatch_compatible(group[0], path.route)
            ),
            None,
        )
        if match_index is None:
            groups.append((path.route, list(path.entries), methods))
            continue
        route, entries, group_methods = groups[match_index]
        entries.extend(path.entries)
        group_methods.update(methods)
        if path.route.specificity_score < route.specificity_score:
            route = path.route
        groups[match_index] = (route, entries, group_methods)

    return tuple(
        CompiledRoutePath(route=route, entries=tuple(entries))
        for route, entries, _methods in groups
    )


def _method_dispatch_compatible(left: RouteDefinition, right: RouteDefinition) -> bool:
    if len(left.segments) != len(right.segments):
        return False
    for left_segment, right_segment in zip(left.segments, right.segments, strict=True):
        if left_segment.kind != right_segment.kind:
            return False
        if left_segment.kind == "static":
            if left_segment.raw != right_segment.raw:
                return False
            continue
        if left_segment.parameter_name != right_segment.parameter_name:
            return False
        if (
            left_segment.converter is not None
            and right_segment.converter is not None
            and left_segment.converter != right_segment.converter
        ):
            return False
    return left.path != right.path


def _build_compiled_urls(self: NinjaAPI) -> list[object]:
    return render_compiled_urlpatterns(self)


def _compiled_paths_from_entries(
    entries: tuple[CompiledRouteEntry, ...],
) -> tuple[CompiledRoutePath, ...]:
    buckets: dict[str, list[CompiledRouteEntry]] = {}
    for entry in entries:
        buckets.setdefault(entry.route.path, []).append(entry)
    return tuple(
        CompiledRoutePath(
            route=build_route_definition(
                method="GET",
                path=path,
                file_path="<compiled>",
                line_number=0,
            ),
            entries=tuple(buckets[path]),
        )
        for path in sorted(
            buckets.keys(),
            key=lambda candidate: (
                build_route_definition(
                    method="GET",
                    path=candidate,
                    file_path="<compiled>",
                    line_number=0,
                ).specificity_score
            ),
        )
    )


__all__ = [
    "CompiledRouteEntry",
    "CompiledRoutePath",
    "HttpMethod",
    "RouteManifest",
    "RouteConflict",
    "RouteDeclaration",
    "RouteDefinition",
    "RouteSegment",
    "build_route_definition",
    "build_route_manifest",
    "classify_route_conflict",
    "collect_compiled_route_entries",
    "collect_declared_routes",
    "compile_router_declarations",
    "compile_router_tree",
    "declare_route",
    "declared_routes",
    "detect_route_conflicts",
    "install_route_graph_compiler",
    "normalize_route_path",
    "parse_route_segments",
    "render_compiled_urlpatterns",
    "resolve_controller_resource_type",
    "validate_compiled_route_entries",
]
