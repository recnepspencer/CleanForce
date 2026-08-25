"""Generate exact request-wire expressions for the compiled TypeScript client."""

from __future__ import annotations

import json
import re
from typing import cast

from pydantic import BaseModel

from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import CompiledHttpOperation, HttpInputLocation
from backend_platform.http.query_encoding import (
    CompiledQueryPlan,
    QueryFieldPlan,
    QueryValueKind,
)

_IDENTIFIER = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")


def request_expression(item: CompiledHttpOperation, base: str = "input") -> str:
    """The wire spec expression, reading fields from the `base` variable —
    `input` for direct inputs, the encoded value for schema-encoded ones."""

    edge = item.definition
    properties = [
        f"operationId: {json.dumps(edge.operation_id)}",
        f"method: {json.dumps(edge.method.value)}",
        f"path: {_path_expression(item, base)}",
    ]
    if edge.input_location is HttpInputLocation.BODY:
        properties.append(f"body: {base}")
    elif edge.input_location is HttpInputLocation.QUERY:
        properties.append(f"query: {_query_expression(item, base)}")
        properties.append(f"queryLimits: {_query_limits_expression(item)}")
    elif edge.input_location is HttpInputLocation.MULTIPART:
        properties.append(f"multipart: {_multipart_expression(item)}")
    elif edge.input_location is HttpInputLocation.COMPOSITE:
        _append_composite(properties, item, base)
    if edge.binary_response is not None or edge.file_response is not None:
        properties.append('responseType: "arraybuffer"')
    return "{ " + ", ".join(properties) + " }"


def _append_composite(properties: list[str], item: CompiledHttpOperation, base: str) -> None:
    binding = item.definition.composite_binding
    assert binding is not None
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    if binding.body_field is not None:
        properties.append(
            "body: "
            + _access(
                base,
                wire_name(
                    binding.body_field,
                    contract.model_fields[binding.body_field],
                ),
            )
        )
    if binding.query_field is not None:
        properties.append(
            "query: "
            + _query_expression(
                item,
                _access(
                    base,
                    wire_name(
                        binding.query_field,
                        contract.model_fields[binding.query_field],
                    ),
                ),
            )
        )
        properties.append(f"queryLimits: {_query_limits_expression(item)}")


def _query_expression(item: CompiledHttpOperation, base: str) -> str:
    plan = cast(CompiledQueryPlan, item.query_plan)
    entries = [
        expression for field in plan.fields for expression in _query_field_expressions(field, base)
    ]
    return "[" + ", ".join(entries) + "]"


def _query_limits_expression(item: CompiledHttpOperation) -> str:
    plan = cast(CompiledQueryPlan, item.query_plan)
    return f"{{ maxValues: {plan.max_values}, maxValueBytes: {plan.max_value_bytes} }}"


def _query_field_expressions(field: QueryFieldPlan, base: str) -> list[str]:
    field_value = _access(base, field.wire_name)
    if field.kind is QueryValueKind.OBJECT:
        return [
            _query_value_expression(
                member.kind,
                _optional_access(field_value, member.wire_name),
                f"{field.wire_name}[{member.wire_name}]",
            )
            for member in field.members
        ]
    return [_query_value_expression(field.kind, field_value, field.wire_name)]


def _query_value_expression(kind: QueryValueKind, value: str, name: str) -> str:
    encoded_name = json.dumps(name)
    if kind is QueryValueKind.REPEATED:
        return f"...({value} ?? []).map((item) => [{encoded_name}, String(item)] as const)"
    return (
        f"...({value} === undefined || {value} === null ? [] : "
        f"[[{encoded_name}, String({value})] as const])"
    )


def _multipart_expression(item: CompiledHttpOperation) -> str:
    binding = item.definition.multipart_binding
    assert binding is not None
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    parts = [_form_part(contract, name) for name in binding.form_fields]
    for file in binding.files:
        filename = (
            ", filename: "
            + _access(
                "input",
                wire_name(
                    file.filename_field,
                    contract.model_fields[file.filename_field],
                ),
            )
            + " ?? undefined"
            if file.filename_field is not None
            else ""
        )
        content_type = (
            _access(
                "input",
                wire_name(
                    file.content_type_field,
                    contract.model_fields[file.content_type_field],
                ),
            )
            if file.content_type_field is not None
            else json.dumps(file.accepted_media_types[0])
        )
        parts.append(
            '{ kind: "file", '
            f"name: {json.dumps(file.part_name)}, data: "
            f"{_access('input', wire_name(file.content_field, contract.model_fields[file.content_field]))}, "
            f"contentType: {content_type}{filename} }}"
        )
    return "[" + ", ".join(parts) + "]"


def _form_part(contract: type[BaseModel], field_name: str) -> str:
    field = contract.model_fields[field_name]
    name = wire_name(field_name, field)
    value = _access("input", name)
    part = f'{{ kind: "field", name: {json.dumps(name)}, value: String({value}) }}'
    if field.is_required():
        return part
    return f"...({value} === undefined || {value} === null ? [] : [{part}])"


def _path_expression(item: CompiledHttpOperation, base: str) -> str:
    path = item.definition.path
    if item.definition.input_location not in {
        HttpInputLocation.PATH,
        HttpInputLocation.COMPOSITE,
        HttpInputLocation.MULTIPART,
    }:
        return json.dumps(path)
    expression = path.replace("`", "\\`")
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    binding = item.definition.composite_binding
    multipart = item.definition.multipart_binding
    path_fields = (
        set(binding.path_fields)
        if binding is not None
        else set(multipart.path_fields)
        if multipart is not None
        else set(contract.model_fields)
    )
    for field_name, field in contract.model_fields.items():
        if field_name not in path_fields:
            continue
        name = wire_name(field_name, field)
        token = re.compile(r"\{(?:[^{}:]+:)?" + re.escape(name) + r"\}")
        replacement = f"${{encodeURIComponent(String({_access(base, name)}))}}"
        expression = token.sub(replacement, expression)
    return f"`{expression}`"


def _access(base: str, name: str) -> str:
    return f"{base}.{name}" if _IDENTIFIER.fullmatch(name) else f"{base}[{json.dumps(name)}]"


def _optional_access(base: str, name: str) -> str:
    return f"{base}?.{name}" if _IDENTIFIER.fullmatch(name) else f"{base}?.[{json.dumps(name)}]"


__all__ = ["request_expression"]
