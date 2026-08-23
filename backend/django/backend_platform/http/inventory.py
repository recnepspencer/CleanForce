"""Reconciling what was compiled, what was installed, and what is documented.

Three witnesses, and they have to be three. The check used to compare compiled
identities against Ninja's route table and against a document produced by asking
Ninja to describe that same route table, so two of the three inventories had one
source and could not disagree. A route installed at the wrong path or serving a
status it never documented agreed with itself.

The document now comes from `openapi`, which never reads a router. What is
compared is the route, not the name: identity, method, path, and the full status
set. A route documented but not served, or served but not documented, is a
difference — and so is one that agrees about its existence while disagreeing
about what it can return.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, cast

from ninja.main import NinjaAPI

from backend_platform.http.definitions import CompiledHttpApi
from backend_platform.http.openapi import documented_routes

Route = tuple[str, str, str, tuple[int, ...]]


class HttpInventoryDiverged(AssertionError):
    pass


def compiled_routes(api: CompiledHttpApi) -> tuple[Route, ...]:
    return tuple(
        sorted(
            (
                item.definition.operation_id,
                item.definition.method.value,
                item.definition.path,
                tuple(sorted({status for status, _ in item.response_contracts})),
            )
            for item in api.operations
        )
    )


def installed_routes(api: NinjaAPI) -> tuple[Route, ...]:
    routes: list[Route] = []
    registrations_value: object = getattr(api, "_routers", ())
    if not isinstance(registrations_value, Iterable):
        return ()
    registrations = cast(Iterable[object], registrations_value)
    for registration in registrations:
        if not isinstance(registration, (tuple, list)):
            continue
        members = cast(Sequence[object], registration)
        if len(members) < 2:
            continue
        prefix, router = members[0], members[1]
        path_operations_value: object = getattr(router, "path_operations", {})
        if not isinstance(prefix, str) or not isinstance(path_operations_value, Mapping):
            continue
        path_operations = cast(Mapping[object, object], path_operations_value)
        for path_value, path_view in path_operations.items():
            operations_value: object = getattr(path_view, "operations", ())
            if not isinstance(path_value, str) or not isinstance(operations_value, Iterable):
                continue
            operations = cast(Iterable[object], operations_value)
            for operation in operations:
                identity = getattr(operation, "operation_id", None)
                methods_value: object = getattr(operation, "methods", ())
                if not isinstance(identity, str) or not isinstance(methods_value, Iterable):
                    continue
                methods = cast(Iterable[object], methods_value)
                statuses = tuple(sorted(_statuses(operation)))
                for method in methods:
                    if isinstance(method, str):
                        routes.append((identity, method, _join(prefix, path_value), statuses))
    return tuple(sorted(routes))


def assert_http_inventory_equality(
    compiled: CompiledHttpApi,
    installed_api: NinjaAPI,
    openapi_document: dict[str, Any],
) -> None:
    expected = compiled_routes(compiled)
    installed = installed_routes(installed_api)
    documented = documented_routes(openapi_document)
    if expected == installed == documented:
        return
    raise HttpInventoryDiverged(
        "compiled/runtime/OpenAPI inventories diverged:\n"
        f"  compiled={expected}\n"
        f"  installed={installed}\n"
        f"  openapi={documented}"
    )


def _statuses(operation: object) -> set[int]:
    models = getattr(operation, "response_models", None)
    if isinstance(models, Mapping):
        typed_models = cast(Mapping[object, object], models)
        return {key for key in typed_models if isinstance(key, int)}
    return set()


def _join(prefix: str, path: str) -> str:
    combined = f"{prefix.rstrip('/')}/{path.lstrip('/')}"
    return combined if combined.startswith("/") else f"/{combined}"
