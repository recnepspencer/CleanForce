"""The OpenAPI document, projected from the compiled API and nothing else.

This module is the point of the phase. The specification's account of the
current system is that "OpenAPI is still a projection of the installed Ninja
routes, not an independently compiled contract whose equality with the runtime
is a precondition for startup" — and a document derived from the routes it is
being compared against cannot disagree with them. Inventory equality against
that document is a tautology: a route installed at the wrong path, with the
wrong success status, or carrying the wrong schema agrees with its own
description in every case.

So nothing here reads a router, a request, or a framework. The document is built
from `CompiledHttpApi`, which is the same artifact the installer receives, and
the two are compared afterwards as independent witnesses.

Ordering is fixed at every level and serialization sorts keys, because the
document is a checked-in artifact whose drift check is only as trustworthy as
its determinism.
"""

from __future__ import annotations

import json
from typing import Any, cast

from backend_platform.diagnostics import CompilationDiagnostic, fail_if_diagnostics
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
)
from backend_platform.http.openapi_requests import request_contract
from backend_platform.http.openapi_schemas import collect_schemas
from backend_platform.http.openapi_validation import openapi_document_diagnostics

OPENAPI_VERSION = "3.1.0"
_REF_TEMPLATE = "#/components/schemas/{model}"


def compiled_openapi_document(api: CompiledHttpApi) -> dict[str, Any]:
    """The exact document bytes approved while this API was compiled."""

    from backend_platform.http.compiler import require_compiled_http_api

    require_compiled_http_api(api)
    value = json.loads(api.openapi_json)
    if not isinstance(value, dict):
        raise TypeError("compiled OpenAPI artifact must be an object")
    return cast(dict[str, Any], value)


def build_openapi_document(api: CompiledHttpApi) -> dict[str, Any]:
    """Compiler-only projection; diagnostics prevent artifact issuance."""

    paths: dict[str, dict[str, Any]] = {}
    schemas: dict[str, Any] = {}
    diagnostics: list[CompilationDiagnostic] = []
    for item in api.operations:
        collect_schemas(item, schemas, diagnostics)
        path = paths.setdefault(item.definition.path, {})
        path[item.definition.method.value.lower()] = _operation(item)
    fail_if_diagnostics(diagnostics)
    document = {
        "openapi": OPENAPI_VERSION,
        "info": {"title": api.title, "version": api.version},
        "paths": {key: paths[key] for key in sorted(paths)},
        "components": {"schemas": {key: schemas[key] for key in sorted(schemas)}},
    }
    fail_if_diagnostics(list(openapi_document_diagnostics(document)))
    return document


def openapi_json(api: CompiledHttpApi) -> str:
    from backend_platform.http.compiler import require_compiled_http_api

    require_compiled_http_api(api)
    return api.openapi_json


def build_openapi_json(api: CompiledHttpApi) -> str:
    """The deterministic bytes sealed into a successfully compiled API."""

    return json.dumps(build_openapi_document(api), indent=2, sort_keys=True) + "\n"


def documented_routes(
    document: dict[str, Any],
) -> tuple[tuple[str, str, str, tuple[int, ...]], ...]:
    """Every route the document describes, as `(operation_id, method, path, statuses)`.

    Returned in the shape the inventory check compares, so a document that
    documents a route the runtime does not serve — or serves a status it does
    not document — is a difference rather than a detail nobody looked at.
    """

    routes: list[tuple[str, str, str, tuple[int, ...]]] = []
    paths_value: object = document.get("paths", {})
    if not isinstance(paths_value, dict):
        return ()
    paths = cast(dict[object, object], paths_value)
    for path_value, path_item_value in paths.items():
        if not isinstance(path_value, str) or not isinstance(path_item_value, dict):
            continue
        path_item = cast(dict[object, object], path_item_value)
        for method_value, operation_value in path_item.items():
            if not isinstance(method_value, str) or not isinstance(operation_value, dict):
                continue
            operation = cast(dict[object, object], operation_value)
            identity = operation.get("operationId")
            if not isinstance(identity, str):
                continue
            responses_value = operation.get("responses", {})
            if isinstance(responses_value, dict):
                response_keys = cast(dict[object, object], responses_value).keys()
                statuses = tuple(
                    sorted(int(key) for key in response_keys if isinstance(key, (str, int)))
                )
            else:
                statuses = ()
            routes.append((identity, method_value.upper(), path_value, statuses))
    return tuple(sorted(routes))


def _operation(item: CompiledHttpOperation) -> dict[str, Any]:
    edge = item.definition
    definition = item.operation.definition
    operation: dict[str, Any] = {
        "operationId": edge.operation_id,
        "summary": edge.summary,
        "tags": list(edge.tags),
        "responses": _responses(item),
        "x-compiled-operation-kind": definition.kind.value,
    }
    if definition.read_authorities:
        operation["x-compiled-reads"] = sorted(definition.read_authorities)
    if definition.written_authorities:
        operation["x-compiled-writes"] = sorted(definition.written_authorities)
    if edge.signed_external_binding is not None:
        operation["x-compiled-signed-external"] = {
            "representation": edge.signed_external_binding.representation,
            "maxBytes": edge.signed_external_binding.max_bytes,
            "terminalStatuses": list(edge.signed_external_binding.terminal_statuses),
            "requiredHeaders": list(edge.signed_external_binding.required_headers),
            "admissionContract": (
                f"{edge.signed_external_binding.admission_contract.__module__}."
                f"{edge.signed_external_binding.admission_contract.__qualname__}"
            ),
        }
    operation.update(request_contract(item))
    return operation


def _responses(item: CompiledHttpOperation) -> dict[str, Any]:
    responses: dict[str, Any] = {}
    for status, contract in item.response_contracts:
        if contract is None:
            responses[str(status)] = {"description": "No Content"}
            continue
        if status == item.definition.success_status and (
            item.definition.binary_response or item.definition.file_response
        ):
            responses[str(status)] = _file_success_response(item)
        else:
            responses[str(status)] = {
                "description": _description(status, item),
                "content": {"application/json": {"schema": {"$ref": _ref(contract)}}},
            }
    binding = item.definition.signed_external_binding
    if binding is not None:
        for status in binding.terminal_statuses:
            responses.setdefault(str(status), {"description": "No Content"})
    return {key: responses[key] for key in sorted(responses)}


def _file_success_response(item: CompiledHttpOperation) -> dict[str, Any]:
    definition = item.definition.binary_response or item.definition.file_response
    assert definition is not None
    response: dict[str, Any] = {
        "description": "Success",
        "content": {
            media_type: {
                "schema": {
                    "type": "string",
                    "format": "binary",
                    "x-compiled-max-bytes": definition.max_bytes,
                }
            }
            for media_type in definition.media_types
        },
    }
    binary = item.definition.binary_response
    if (
        binary is None
        or binary.filename_field is not None
        or binary.disposition.value == "attachment"
    ):
        response["headers"] = {
            "Content-Disposition": {
                "description": "Compiled binary disposition and optional filename.",
                "schema": {"type": "string"},
            }
        }
    return response


def _description(status: int, item: CompiledHttpOperation) -> str:
    if status == item.definition.success_status:
        return "Success"
    for problem in item.operation.definition.problems:
        if problem.status == status:
            return problem.problem_id
    return "Platform problem"


def _ref(contract: type[object]) -> str:
    return _REF_TEMPLATE.format(model=contract.__name__)
