"""Collect the exact component schemas referenced by compiled HTTP edges."""

from __future__ import annotations

from functools import cache
from typing import Any, cast

from pydantic import BaseModel

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.definitions import CompiledHttpOperation, HttpInputLocation
from backend_platform.http.query_encoding import CompiledQueryPlan, QueryValueKind

_REF_TEMPLATE = "#/components/schemas/{model}"


def collect_schemas(
    item: CompiledHttpOperation,
    schemas: dict[str, Any],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    referenced = tuple(
        contract
        for status, contract in item.response_contracts
        if not (
            status == item.definition.success_status
            and (
                item.definition.binary_response is not None
                or item.definition.file_response is not None
            )
        )
    )
    location = item.definition.input_location
    if location is HttpInputLocation.BODY:
        referenced = (item.operation.definition.input_contract, *referenced)
    elif location is HttpInputLocation.COMPOSITE:
        referenced = (*_composite_contracts(item), *referenced)
    elif location is HttpInputLocation.QUERY:
        plan = cast(CompiledQueryPlan, item.query_plan)
        referenced = (*_query_contracts(plan), *referenced)
    for contract in referenced:
        _add_schema(cast(type[BaseModel], contract), schemas, diagnostics)


def _composite_contracts(item: CompiledHttpOperation) -> tuple[type[object], ...]:
    binding = item.definition.composite_binding
    assert binding is not None
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    return tuple(
        cast(type[object], contract.model_fields[name].annotation)
        for name in (binding.query_field, binding.body_field)
        if name is not None
    )


def _query_contracts(plan: CompiledQueryPlan) -> tuple[type[BaseModel], ...]:
    return tuple(
        field.nested_contract
        for field in plan.fields
        if field.kind is QueryValueKind.OBJECT and field.nested_contract is not None
    )


def _add_schema(
    contract: type[BaseModel],
    schemas: dict[str, Any],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    # Pydantic schema generation is the dominant cost of the HTTP compiler.
    # A compiled API references the same input/output models across many
    # edges; cache the immutable schema projection once per model class.
    schema = dict(_model_json_schema(contract))
    nested = schema.pop("$defs", {})
    _merge(contract.__name__, schema, schemas, diagnostics)
    for name, value in nested.items():
        _merge(name, value, schemas, diagnostics)


@cache
def _model_json_schema(contract: type[BaseModel]) -> dict[str, Any]:
    return contract.model_json_schema(ref_template=_REF_TEMPLATE, by_alias=True)


def _merge(
    name: str,
    schema: dict[str, Any],
    schemas: dict[str, Any],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    normalized = {key: schema[key] for key in sorted(schema)}
    existing = schemas.get(name)
    if existing is not None and existing != normalized:
        diagnostics.append(
            CompilationDiagnostic(
                "http.schema_name_collision",
                name,
                "different JSON schemas share one OpenAPI component name",
            )
        )
        return
    schemas[name] = normalized


__all__ = ["collect_schemas"]
