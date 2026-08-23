from __future__ import annotations

from backend_platform.api.routing import RouteManifest, build_route_manifest
from backend_platform.authorization.runtime.contracts import AuthorizationDecision
from backend_platform.contracts import ProjectionContract


class RouteGraphSourceProjection(ProjectionContract):
    file: str
    line: int


class RouteGraphHandlerProjection(ProjectionContract):
    module: str
    name: str


class RouteGraphOperationProjection(ProjectionContract):
    method: str
    path: str
    tags: tuple[str, ...] = ()
    handler: RouteGraphHandlerProjection
    source: RouteGraphSourceProjection
    status_policy: str | None = None


class RouteGraphTagProjection(ProjectionContract):
    tag: str
    operations: tuple[RouteGraphOperationProjection, ...] = ()


class RouteGraphConflictSideProjection(ProjectionContract):
    method: str
    path: str
    file: str
    line: int


class RouteGraphConflictProjection(ProjectionContract):
    kind: str
    left: RouteGraphConflictSideProjection
    right: RouteGraphConflictSideProjection


class RouteGraphSummaryProjection(ProjectionContract):
    declaration_count: int
    compiled_path_count: int
    conflict_count: int


class RouteGraphProjection(ProjectionContract):
    summary: RouteGraphSummaryProjection
    operations_by_tag: tuple[RouteGraphTagProjection, ...] = ()
    conflicts: tuple[RouteGraphConflictProjection, ...] = ()
    boundary_decisions: tuple[AuthorizationDecision, ...] = ()


def route_graph_projection(
    api,
    *,
    boundary_decisions: tuple[AuthorizationDecision, ...] = (),
) -> RouteGraphProjection:
    manifest = build_route_manifest(api)
    declaration_index = _declaration_index(manifest)
    return RouteGraphProjection(
        summary=RouteGraphSummaryProjection(
            declaration_count=len(manifest.declarations),
            compiled_path_count=len(manifest.compiled_paths),
            conflict_count=len(manifest.conflicts),
        ),
        operations_by_tag=_operations_by_tag(manifest, declaration_index=declaration_index),
        conflicts=tuple(_project_conflict(conflict) for conflict in manifest.conflicts),
        boundary_decisions=boundary_decisions,
    )


def _operations_by_tag(
    manifest: RouteManifest,
    *,
    declaration_index: dict[tuple[str, tuple[str, ...]], object],
) -> tuple[RouteGraphTagProjection, ...]:
    grouped: dict[str, list[RouteGraphOperationProjection]] = {}
    for operation in _operations(manifest, declaration_index=declaration_index):
        tags = operation.tags or ("untagged",)
        for tag in tags:
            grouped.setdefault(str(tag), []).append(operation)
    return tuple(
        RouteGraphTagProjection(
            tag=tag,
            operations=tuple(sorted(grouped[tag], key=lambda item: (item.path, item.method))),
        )
        for tag in sorted(grouped.keys())
    )


def _operations(
    manifest: RouteManifest,
    *,
    declaration_index: dict[tuple[str, tuple[str, ...]], object],
) -> tuple[RouteGraphOperationProjection, ...]:
    operations: list[RouteGraphOperationProjection] = []
    seen: set[tuple[str, str, str]] = set()
    for compiled_path in manifest.compiled_paths:
        for entry in compiled_path.entries:
            handler = getattr(entry.operation.view_func, "__wrapped__", entry.operation.view_func)
            handler_name = getattr(
                handler, "__qualname__", getattr(handler, "__name__", "<unknown>")
            )
            operation_key = (entry.route.method, entry.route.path, handler_name)
            if operation_key in seen:
                continue
            seen.add(operation_key)
            declaration = declaration_index.get((entry.route.method, entry.route.structural_shape))
            operations.append(
                RouteGraphOperationProjection(
                    method=entry.route.method,
                    path=entry.route.path,
                    tags=tuple(dict.fromkeys(getattr(entry.operation, "tags", ()) or ())),
                    handler=RouteGraphHandlerProjection(
                        module=getattr(handler, "__module__", "<unknown>"),
                        name=handler_name,
                    ),
                    source=RouteGraphSourceProjection(
                        file=(
                            declaration.source_file
                            if declaration is not None
                            else entry.route.file_path
                        ),
                        line=(
                            declaration.source_line
                            if declaration is not None
                            else entry.route.line_number
                        ),
                    ),
                    status_policy=(declaration.status_policy if declaration is not None else None),
                )
            )
    return tuple(sorted(operations, key=lambda item: (item.path, item.method, item.handler.name)))


def _project_conflict(conflict) -> RouteGraphConflictProjection:
    return RouteGraphConflictProjection(
        kind=conflict.kind,
        left=RouteGraphConflictSideProjection(
            method=conflict.left.method,
            path=conflict.left.path,
            file=conflict.left.file_path,
            line=conflict.left.line_number,
        ),
        right=RouteGraphConflictSideProjection(
            method=conflict.right.method,
            path=conflict.right.path,
            file=conflict.right.file_path,
            line=conflict.right.line_number,
        ),
    )


def _declaration_index(manifest: RouteManifest) -> dict[tuple[str, tuple[str, ...]], object]:
    return {
        (declaration.definition.method, declaration.definition.structural_shape): declaration
        for declaration in manifest.declarations
    }


__all__ = [
    "RouteGraphConflictProjection",
    "RouteGraphConflictSideProjection",
    "RouteGraphHandlerProjection",
    "RouteGraphOperationProjection",
    "RouteGraphProjection",
    "RouteGraphSourceProjection",
    "RouteGraphSummaryProjection",
    "RouteGraphTagProjection",
    "route_graph_projection",
]
