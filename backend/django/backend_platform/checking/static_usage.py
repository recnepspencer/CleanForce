"""Direct source checks for deprecated and raw API usage."""

from __future__ import annotations

import ast
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from django.core.checks import Error, Tags, Warning, register

from .common import iter_python_files_for_apps
from .route_ast import router_nodes_in_file

_MANUAL_REQUEST_CONSTRUCTION_TARGETS = {
    "build_request",
    "route_request_collection",
    "route_request_resource",
}


@register(Tags.compatibility)
def check_manual_request_construction_usage(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Warning]:
    warnings: list[Warning] = []
    for file_path in iter_python_files_for_apps(app_configs):
        if file_path.name != "api.py":
            continue
        manual_names = manual_request_construction_names_in_file(file_path)
        if manual_names:
            warnings.append(
                Warning(
                    f"Manual request construction found in '{file_path}'.",
                    hint=(
                        "Prefer controller-generated endpoint binding over feature-local request glue: "
                        + ", ".join(sorted(manual_names))
                        + "."
                    ),
                    obj=str(file_path),
                    id="backend_platform.W002",
                )
            )
    return warnings


@register(Tags.compatibility)
def check_direct_route_registration_usage(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    for file_path in iter_python_files_for_apps(app_configs):
        direct_methods = direct_route_registration_methods_in_file(file_path)
        if direct_methods:
            errors.append(
                Error(
                    f"Direct router registration found in '{file_path}'.",
                    hint=(
                        "Register routes through backend_platform endpoint declaration helpers instead of "
                        f"raw router decorators/calls: {', '.join(sorted(direct_methods))}."
                    ),
                    obj=str(file_path),
                    id="backend_platform.E037",
                )
            )
    return errors


def manual_request_construction_names_in_file(file_path: Path) -> set[str]:
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    except (OSError, SyntaxError):
        return set()
    imported_names: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom):
            continue
        if node.module not in {
            "backend_platform.api",
            "backend_platform.api.requests",
            "backend_platform.requests",
        }:
            continue
        for alias in node.names:
            if alias.name in _MANUAL_REQUEST_CONSTRUCTION_TARGETS:
                imported_names[alias.asname or alias.name] = alias.name
    return {
        imported_names[node.func.id]
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in imported_names
    }


def direct_route_registration_methods_in_file(file_path: Path) -> set[str]:
    return {
        observed_route.definition.method.lower()
        for router_node in router_nodes_in_file(file_path, module_name="<direct-check>")
        for observed_route in router_node.routes
        if observed_route.source_kind == "raw"
    }
