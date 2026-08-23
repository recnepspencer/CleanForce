from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ninja.main import NinjaAPI

from backend_platform.api.routing import RouteManifest, build_route_manifest


@dataclass(frozen=True, slots=True)
class RouteManifestView:
    manifest: RouteManifest

    def emitted_paths(self) -> tuple[str, ...]:
        return tuple(path.route.path for path in self.manifest.compiled_paths)

    def conflict_kinds(self) -> tuple[str, ...]:
        return tuple(conflict.kind for conflict in self.manifest.conflicts)

    def declaration_paths(self) -> tuple[str, ...]:
        return tuple(declaration.normalized_path for declaration in self.manifest.declarations)

    def declaration_count(self) -> int:
        return len(self.manifest.declarations)

    def compiled_path_count(self) -> int:
        return len(self.manifest.compiled_paths)

    def conflict_count(self) -> int:
        return len(self.manifest.conflicts)

    def declarations(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            {
                "method": declaration.method,
                "path": declaration.normalized_path,
                "status_policy": declaration.status_policy,
                "source": {
                    "file": declaration.source_file,
                    "line": declaration.source_line,
                },
                "router_identity": declaration.router_identity,
            }
            for declaration in self.manifest.declarations
        )

    def compiled(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            {
                "path": compiled_path.route.path,
                "methods": tuple(entry.route.method for entry in compiled_path.entries),
                "operation_count": len(compiled_path.entries),
            }
            for compiled_path in self.manifest.compiled_paths
        )

    def operations(self) -> tuple[dict[str, Any], ...]:
        declaration_index = self._declaration_index()
        operations: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        for compiled_path in self.manifest.compiled_paths:
            for entry in compiled_path.entries:
                method = entry.route.method
                path = entry.route.path
                handler = getattr(
                    entry.operation.view_func, "__wrapped__", entry.operation.view_func
                )
                handler_module = getattr(handler, "__module__", "<unknown>")
                handler_name = getattr(
                    handler, "__qualname__", getattr(handler, "__name__", "<unknown>")
                )
                operation_key = (method, path, handler_name)
                if operation_key in seen:
                    continue
                seen.add(operation_key)
                declaration = declaration_index.get((method, entry.route.structural_shape))
                source = {
                    "file": declaration.source_file
                    if declaration is not None
                    else entry.route.file_path,
                    "line": declaration.source_line
                    if declaration is not None
                    else entry.route.line_number,
                }
                operations.append(
                    {
                        "method": method,
                        "path": path,
                        "tags": tuple(dict.fromkeys(getattr(entry.operation, "tags", ()) or ())),
                        "handler": {
                            "module": handler_module,
                            "name": handler_name,
                        },
                        "source": source,
                        "status_policy": declaration.status_policy
                        if declaration is not None
                        else None,
                    }
                )
        return tuple(
            sorted(
                operations, key=lambda item: (item["path"], item["method"], item["handler"]["name"])
            )
        )

    def operations_by_tag(self) -> tuple[dict[str, Any], ...]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for operation in self.operations():
            tags = operation["tags"] or ("untagged",)
            for tag in tags:
                grouped.setdefault(str(tag), []).append(operation)
        return tuple(
            {
                "tag": tag,
                "operations": tuple(
                    sorted(grouped[tag], key=lambda item: (item["path"], item["method"]))
                ),
            }
            for tag in sorted(grouped.keys())
        )

    def conflicts(self) -> tuple[dict[str, Any], ...]:
        return tuple(
            {
                "kind": conflict.kind,
                "left": {
                    "method": conflict.left.method,
                    "path": conflict.left.path,
                    "file": conflict.left.file_path,
                    "line": conflict.left.line_number,
                },
                "right": {
                    "method": conflict.right.method,
                    "path": conflict.right.path,
                    "file": conflict.right.file_path,
                    "line": conflict.right.line_number,
                },
            }
            for conflict in self.manifest.conflicts
        )

    def summary(self) -> dict[str, int]:
        return {
            "declaration_count": self.declaration_count(),
            "compiled_path_count": self.compiled_path_count(),
            "conflict_count": self.conflict_count(),
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary(),
            "declarations": self.declarations(),
            "compiled": self.compiled(),
            "operations": self.operations(),
            "operations_by_tag": self.operations_by_tag(),
            "conflicts": self.conflicts(),
        }

    def markdown(self) -> str:
        lines = [
            "# Route Graph",
            "",
            f"- Declarations: {self.declaration_count()}",
            f"- Compiled paths: {self.compiled_path_count()}",
            f"- Conflicts: {self.conflict_count()}",
            "",
            "## Operations By Tag",
        ]
        for group in self.operations_by_tag():
            lines.append("")
            lines.append(f"### {group['tag']}")
            for operation in group["operations"]:
                lines.append(
                    f"- `{operation['method']}` `{operation['path']}` -> "
                    f"`{operation['handler']['module']}.{operation['handler']['name']}`"
                )
        lines.append("")
        lines.append("## Conflicts")
        if not self.manifest.conflicts:
            lines.append("")
            lines.append("- none")
        else:
            for conflict in self.conflicts():
                lines.append("")
                lines.append(
                    f"- `{conflict['kind']}`: "
                    f"`{conflict['left']['method']} {conflict['left']['path']}` "
                    f"<-> `{conflict['right']['method']} {conflict['right']['path']}`"
                )
        return "\n".join(lines)

    def _declaration_index(self) -> dict[tuple[str, tuple[str, ...]], Any]:
        return {
            (declaration.definition.method, declaration.definition.structural_shape): declaration
            for declaration in self.manifest.declarations
        }


def route_manifest(api: NinjaAPI) -> RouteManifest:
    return build_route_manifest(api)


def route_manifest_view(api: NinjaAPI) -> RouteManifestView:
    return RouteManifestView(manifest=route_manifest(api))


__all__ = [
    "RouteManifestView",
    "route_manifest",
    "route_manifest_view",
]
