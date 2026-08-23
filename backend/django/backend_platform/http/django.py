"""Install a compiler-approved HTTP artifact onto a Django Ninja API."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

from ninja import NinjaAPI, Router
from ninja.errors import ValidationError

from backend_platform.api.routing import HttpMethod as RoutingHttpMethod
from backend_platform.api.routing import build_route_definition
from backend_platform.compiler import CompiledApplication
from backend_platform.execution._context_issuance import execution_context_issuance_authority
from backend_platform.execution.channel import (
    DeploymentInvocationAuthority,
    deployment_invocation_authority_issuer,
)
from backend_platform.execution.context_admission import AdmittedExecutionContext
from backend_platform.http.compiler import require_compiled_http_api
from backend_platform.http.definitions import CompiledHttpApi, CompiledHttpOperation
from backend_platform.http.endpoint_runtime import build_endpoint
from backend_platform.http.openapi import compiled_openapi_document
from backend_platform.http.openapi_references import resolved_openapi_operation
from backend_platform.request_diagnostics import validation_error_response


def install_compiled_http_api(
    api: NinjaAPI,
    compiled: object,
    *,
    operation_ids: tuple[str, ...] | None = None,
) -> None:
    approved = require_compiled_http_api(compiled)
    selected_ids = frozenset(operation_ids) if operation_ids is not None else None
    operations = tuple(
        operation
        for operation in approved.operations
        if selected_ids is None or operation.definition.operation_id in selected_ids
    )
    api.add_exception_handler(ValidationError, validation_error_response)
    router = Router()
    invocations = _issue_invocation_authority(approved.application)
    add_operation = cast(Callable[..., None], router.add_api_operation)
    openapi = compiled_openapi_document(approved)
    for operation in sorted(operations, key=_route_install_order):
        endpoint = build_endpoint(
            operation,
            approved.context_factory,
            invocations,
            _admit_execution_context,
        )
        add_operation(
            operation.definition.path,
            [operation.definition.method.value],
            endpoint,
            response=_framework_response_contracts(operation),
            operation_id=operation.definition.operation_id,
            summary=operation.definition.summary,
            tags=list(operation.definition.tags),
            openapi_extra=_compiled_http_extra(openapi, operation),
        )
    api.add_router("", router)
    _install_compiled_openapi_projection(api, approved, openapi, operations)


def mounted_compiled_api(compiled: object, *, urls_namespace: str | None = None) -> NinjaAPI:
    approved = require_compiled_http_api(compiled)
    api = NinjaAPI(
        title=approved.title,
        version=approved.version,
        urls_namespace=urls_namespace or approved.api_id,
    )
    install_compiled_http_api(api, approved)
    return api


def _issue_invocation_authority(
    application: CompiledApplication,
) -> DeploymentInvocationAuthority:
    return deployment_invocation_authority_issuer.issue(application)


def _admit_execution_context(context: object) -> AdmittedExecutionContext:
    return execution_context_issuance_authority.issue(context)


def _route_install_order(operation: CompiledHttpOperation) -> tuple[object, ...]:
    definition = operation.definition
    return build_route_definition(
        method=cast(RoutingHttpMethod, definition.method.value.upper()),
        path=definition.path,
        file_path="<compiled-http>",
        line_number=0,
    ).specificity_score


def _framework_response_contracts(operation: CompiledHttpOperation) -> dict[int, object]:
    responses: dict[int, object] = dict(operation.response_contracts)
    definition = operation.definition
    if definition.binary_response is not None or definition.file_response is not None:
        responses[definition.success_status] = None
    return responses


def _compiled_http_extra(
    document: dict[str, object],
    operation: CompiledHttpOperation,
) -> dict[str, object]:
    projected = resolved_openapi_operation(
        document,
        operation.definition.method.value,
        operation.definition.path,
    )
    return {
        key: json.loads(json.dumps(projected[key]))
        for key in ("requestBody", "responses")
        if key in projected
    }


def _install_compiled_openapi_projection(
    api: NinjaAPI,
    compiled: CompiledHttpApi,
    document: dict[str, object],
    operations: tuple[CompiledHttpOperation, ...],
) -> None:
    generated = api.get_openapi_schema

    def projected(*args: object, **kwargs: object) -> dict[str, object]:
        result = cast(dict[str, object], generated(*args, **kwargs))
        prefix = str(kwargs.get("path_prefix", args[0] if args else "/api/")).rstrip("/")
        paths = cast(dict[str, object], result["paths"])
        for operation in operations:
            definition = operation.definition
            installed_path = f"{prefix}/{definition.path.lstrip('/')}"
            path_item = cast(dict[str, object], paths[installed_path])
            source = resolved_openapi_operation(document, definition.method.value, definition.path)
            path_item[definition.method.value.lower()] = json.loads(json.dumps(source))
        return result

    api.get_openapi_schema = projected


__all__ = ["install_compiled_http_api", "mounted_compiled_api"]
