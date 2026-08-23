"""Lower and validate individual HTTP edges during compilation."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from backend_platform.compiler.operations import CompiledOperation
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http._issuance import issue_compiled_http_operation
from backend_platform.http.definitions import (
    CompiledHttpOperation,
    HttpApiDefinition,
    HttpInputLocation,
    HttpOperationDefinition,
)
from backend_platform.http.edge_validation import validate_edge
from backend_platform.http.query_encoding import compile_query_plan
from backend_platform.http.responses import response_contracts, response_diagnostics
from backend_platform.http.retry import edge_retry_diagnostics


def compile_edges(
    definition: HttpApiDefinition,
    operations: dict[str, CompiledOperation],
    adapter_bindings: tuple[object, ...],
) -> tuple[tuple[CompiledHttpOperation, ...], tuple[CompilationDiagnostic, ...]]:
    diagnostics: list[CompilationDiagnostic] = []
    compiled: list[CompiledHttpOperation] = []
    for edge in definition.operations:
        operation = operations.get(edge.operation_id)
        if operation is None:
            diagnostics.append(
                _diagnostic(
                    "http.operation_unknown", edge.operation_id, "operation is not compiled"
                )
            )
            continue
        edge_diagnostics = validate_edge(
            edge,
            operation.definition.input_contract,
            operation.definition.output_contract,
        )
        edge_diagnostics = (
            *edge_diagnostics,
            *_signed_admission_diagnostics(edge, adapter_bindings),
        )
        diagnostics.extend(edge_diagnostics)
        diagnostics.extend(response_diagnostics(edge, operation))
        diagnostics.extend(edge_retry_diagnostics(operation, edge.retry, edge.method.value))
        if edge_diagnostics:
            continue
        query_plan = None
        query_contract = _query_contract(edge, operation)
        if query_contract is not None:
            query_plan, query_diagnostics = compile_query_plan(
                query_contract,
                f"http.{edge.operation_id}",
                edge.source,
            )
            diagnostics.extend(query_diagnostics)
            if query_diagnostics:
                continue
        compiled.append(
            issue_compiled_http_operation(
                edge,
                operation,
                response_contracts(edge, operation),
                query_plan,
            )
        )
    return tuple(compiled), tuple(diagnostics)


def _signed_admission_diagnostics(
    edge: HttpOperationDefinition,
    adapter_bindings: tuple[object, ...],
) -> tuple[CompilationDiagnostic, ...]:
    binding = edge.signed_external_binding
    if binding is None:
        return ()
    matches = tuple(
        item
        for item in adapter_bindings
        if getattr(item, "contract", None) is binding.admission_contract
    )
    if len(matches) == 1:
        return ()
    if not matches:
        return (
            _diagnostic(
                "http.signed_admission_provider_missing",
                edge.operation_id,
                "signed external edges require exactly one compiled admission provider",
            ),
        )
    return (
        _diagnostic(
            "http.signed_admission_provider_duplicate",
            edge.operation_id,
            "signed external edges cannot have multiple admission providers",
        ),
    )


def _query_contract(
    edge: HttpOperationDefinition,
    operation: CompiledOperation,
) -> type[BaseModel] | None:
    if edge.input_location is HttpInputLocation.QUERY:
        return cast(type[BaseModel], operation.definition.input_contract)
    binding = edge.composite_binding
    if edge.input_location is not HttpInputLocation.COMPOSITE or binding is None:
        return None
    if binding.query_field is None:
        return None
    contract = cast(type[BaseModel], operation.definition.input_contract)
    return cast(type[BaseModel], contract.model_fields[binding.query_field].annotation)


def _diagnostic(code: str, location: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"http.{location}", message)


__all__ = ["compile_edges"]
