"""Compile a closed, status-aware TypeScript client from HTTP edges."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from types import UnionType
from typing import Annotated, Literal, Union, get_args, get_origin
from uuid import UUID

from pydantic import BaseModel, JsonValue

from backend_platform.diagnostics import CompilationDiagnostic, fail_if_diagnostics
from backend_platform.http.client_requests import request_expression
from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
)

_SCALARS: dict[object, str] = {
    str: "string",
    int: "number",
    float: "number",
    bool: "boolean",
    bytes: "Uint8Array | Blob",
}
_IDENTIFIER = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")


class UnsupportedClientType(TypeError):
    pass


def generate_typescript_client(api: CompiledHttpApi) -> str:
    """Return the exact client bytes approved during API compilation."""

    from backend_platform.http.compiler import require_compiled_http_api

    require_compiled_http_api(api)
    return api.typescript_client


def build_typescript_contract(contract: type[BaseModel]) -> tuple[str, ...]:
    """Render one contract through the same closed diagnostic path as an API.

    This narrow compiler surface is useful to tooling that validates candidate
    contracts before assembling an HTTP definition. It never returns partial
    output when a field cannot be represented.
    """

    diagnostics: list[CompilationDiagnostic] = []
    lines = _typescript_contract(contract, diagnostics)
    fail_if_diagnostics(diagnostics)
    return tuple(lines)


def build_typescript_client(api: CompiledHttpApi) -> str:
    """Compiler-only generator; failures prevent a compiled API from existing."""

    contracts = collect_model_contracts(api.operations)
    diagnostics = list(client_identity_diagnostics(api.operations, contracts))
    lines = [
        "// Generated from CompiledHttpApi. Do not edit.",
        "",
        "export type CompiledJsonValue = null | boolean | number | string | CompiledJsonValue[] | { [key: string]: CompiledJsonValue };",
        "",
    ]
    for contract in contracts:
        lines.extend(_typescript_contract(contract, diagnostics))
        lines.append("")
    fail_if_diagnostics(diagnostics)
    lines.extend(
        [
            "export interface CompiledRequestSpec {",
            "  operationId: string;",
            "  method: string;",
            "  path: string;",
            "  query?: readonly (readonly [string, string])[];",
            "  queryLimits?: CompiledQueryLimits;",
            "  body?: unknown;",
            "  multipart?: readonly CompiledMultipartPart[];",
            '  responseType?: "json" | "arraybuffer";',
            "}",
            "",
            "export interface CompiledQueryLimits {",
            "  maxValues: number;",
            "  maxValueBytes: number;",
            "}",
            "",
            "export type CompiledMultipartPart =",
            '  | { kind: "field"; name: string; value: string }',
            '  | { kind: "file"; name: string; data: Blob | Uint8Array; filename?: string; contentType: string };',
            "",
            "export interface CompiledBinaryBody {",
            "  content: ArrayBuffer;",
            "  contentType: string;",
            "  filename?: string;",
            "}",
            "",
            "export interface CompiledResponse {",
            "  status: number;",
            "  body: unknown;",
            "}",
            "",
            "export type CompiledRequest = "
            "(request: CompiledRequestSpec) => Promise<CompiledResponse>;",
            "",
        ]
    )
    for item in api.operations:
        if item.definition.signed_external_binding is not None:
            continue
        lines.extend(_typescript_operation(item))
    lines.extend(
        [
            "export const compiledOperationFunctions = Object.freeze({",
            *(
                f"  {json.dumps(item.definition.operation_id)}: {_safe_identifier(item.definition.operation_id)},"
                for item in api.operations
                if item.definition.signed_external_binding is None
            ),
            "});",
            "",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def client_identity_diagnostics(
    operations: tuple[CompiledHttpOperation, ...],
    contracts: tuple[type[BaseModel], ...] | None = None,
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    operation_names: dict[str, list[str]] = {}
    for item in operations:
        if item.definition.signed_external_binding is not None:
            continue
        operation_id = item.definition.operation_id
        operation_names.setdefault(_safe_identifier(operation_id), []).append(operation_id)
    for name, identities in sorted(operation_names.items()):
        if len(identities) > 1:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_operation_name_collision",
                    name,
                    f"operation ids collapse to one TypeScript identifier: {tuple(identities)!r}",
                )
            )
    for contract in contracts or collect_model_contracts(operations):
        if not _IDENTIFIER.fullmatch(contract.__name__):
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_schema_name_invalid",
                    contract.__name__,
                    "schema name is not a TypeScript identifier",
                )
            )
    return tuple(diagnostics)


def collect_model_contracts(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[type[BaseModel], ...]:
    """Every model reachable from an input or any possible response."""

    found: dict[tuple[str, str], type[BaseModel]] = {}

    def collect(annotation: object) -> None:
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            key = (annotation.__module__, annotation.__qualname__)
            if key in found:
                return
            found[key] = annotation
            for field in annotation.model_fields.values():
                collect(field.annotation)
            return
        origin = get_origin(annotation)
        for argument in get_args(annotation) if origin is not None else ():
            collect(argument)

    for item in operations:
        if item.definition.signed_external_binding is not None:
            continue
        collect(item.operation.definition.input_contract)
        for _, contract in item.response_contracts:
            collect(contract)
    return tuple(
        sorted(found.values(), key=lambda item: (item.__name__, item.__module__, item.__qualname__))
    )


def _typescript_operation(item: CompiledHttpOperation) -> list[str]:
    definition = item.operation.definition
    function_name = _safe_identifier(definition.operation_id)
    result_name = f"{function_name[:1].upper()}{function_name[1:]}Result"
    variants = [
        _result_variant(item, status, contract) for status, contract in item.response_contracts
    ]
    request = request_expression(item)
    lines = [
        f"export type {result_name} =",
        *(f"  | {variant}" for variant in variants),
        "",
        f"// operation-id: {definition.operation_id}",
        f"export const {function_name} = async (",
        f"  request: CompiledRequest, input: {definition.input_contract.__name__}",
        f"): Promise<{result_name}> => {{",
        f"  const response = await request({request});",
        "  switch (response.status) {",
    ]
    for status, contract in item.response_contracts:
        payload = "value" if status == item.definition.success_status else "problem"
        contract_name = (
            "CompiledBinaryBody"
            if payload == "value"
            and (
                item.definition.binary_response is not None
                or item.definition.file_response is not None
            )
            else contract.__name__
        )
        lines.extend(
            [
                f"    case {status}:",
                f"      return {{ ok: {'true' if payload == 'value' else 'false'}, "
                f"status: {status}, {payload}: response.body as {contract_name} }};",
            ]
        )
    lines.extend(
        [
            "    default:",
            f"      throw new Error(`Unexpected status ${{response.status}} for "
            f"{definition.operation_id}`);",
            "  }",
            "};",
            "",
        ]
    )
    return lines


def _result_variant(
    item: CompiledHttpOperation,
    status: int,
    contract: type[object],
) -> str:
    if status == item.definition.success_status:
        name = (
            "CompiledBinaryBody"
            if (
                item.definition.binary_response is not None
                or item.definition.file_response is not None
            )
            else contract.__name__
        )
        return f"{{ ok: true; status: {status}; value: {name} }}"
    return f"{{ ok: false; status: {status}; problem: {contract.__name__} }}"


def _typescript_contract(
    contract: type[object],
    diagnostics: list[CompilationDiagnostic],
) -> list[str]:
    if not issubclass(contract, BaseModel):
        raise TypeError("frontend contracts require Pydantic models")
    if getattr(contract, "__pydantic_root_model__", False):
        root = contract.model_fields["root"]
        try:
            rendered = typescript_type(root.annotation)
        except UnsupportedClientType as error:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_type_unsupported",
                    f"{contract.__name__}.root",
                    str(error),
                )
            )
            rendered = "never"
        return [f"export type {contract.__name__} = {rendered};"]
    lines = [f"export interface {contract.__name__} {{"]
    for field_name, field in contract.model_fields.items():
        name = wire_name(field_name, field)
        optional = "" if field.is_required() else "?"
        try:
            rendered = typescript_type(field.annotation)
        except UnsupportedClientType as error:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_type_unsupported",
                    f"{contract.__name__}.{name}",
                    str(error),
                )
            )
            rendered = "never"
        property_name = name if _IDENTIFIER.fullmatch(name) else json.dumps(name)
        lines.append(f"  {property_name}{optional}: {rendered};")
    lines.append("}")
    return lines


def typescript_type(annotation: object) -> str:
    if annotation is JsonValue:
        return "CompiledJsonValue"
    if annotation in _SCALARS:
        return _SCALARS[annotation]
    if annotation is type(None):
        return "null"
    if annotation is UUID or annotation is date or annotation is datetime or annotation is time:
        return "string"
    if annotation is Decimal:
        return "number"
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return " | ".join(_typescript_literal(member.value) for member in annotation)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation.__name__
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is Annotated and args:
        return typescript_type(args[0])
    if origin is Literal and args:
        return " | ".join(_typescript_literal(item) for item in args)
    if origin in {Union, UnionType} and args:
        return " | ".join(sorted({typescript_type(item) for item in args}))
    if origin in {list, tuple, set, frozenset} and args:
        return f"{typescript_type(args[0])}[]"
    if origin is dict and len(args) == 2:
        return f"Record<{typescript_type(args[0])}, {typescript_type(args[1])}>"
    raise UnsupportedClientType(f"no TypeScript spelling for {annotation!r}")


def _typescript_literal(value: object) -> str:
    if value is None or isinstance(value, (str, int, float, bool)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    raise UnsupportedClientType(f"no TypeScript literal spelling for {value!r}")


def _safe_identifier(operation_id: str) -> str:
    words = [word for word in re.split(r"[^A-Za-z0-9]+", operation_id) if word]
    if not words:
        return "operation"
    candidate = words[0] + "".join(word[:1].upper() + word[1:] for word in words[1:])
    return candidate if not candidate[0].isdigit() else f"operation{candidate}"


__all__ = [
    "UnsupportedClientType",
    "build_typescript_contract",
    "build_typescript_client",
    "client_identity_diagnostics",
    "collect_model_contracts",
    "generate_typescript_client",
    "typescript_type",
]
