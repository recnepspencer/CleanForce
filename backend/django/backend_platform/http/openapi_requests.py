"""Project compiled request representations into OpenAPI 3.1 operations."""

from __future__ import annotations

from functools import cache
from typing import Any, cast

from pydantic import BaseModel

from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import CompiledHttpOperation, HttpInputLocation
from backend_platform.http.paths import path_parameters
from backend_platform.http.query_encoding import CompiledQueryPlan, QueryValueKind

_REF_TEMPLATE = "#/components/schemas/{model}"


def request_contract(item: CompiledHttpOperation) -> dict[str, Any]:
    edge = item.definition
    if edge.signed_external_binding is not None:
        binding = edge.signed_external_binding
        contract: dict[str, Any] = {
            "requestBody": {
                "required": True,
                "content": {
                    "application/octet-stream": {
                        "schema": {
                            "type": "string",
                            "format": "binary",
                            "x-compiled-max-bytes": binding.max_bytes,
                        }
                    }
                },
            }
        }
        if binding.required_headers:
            contract["parameters"] = [
                {
                    "name": header,
                    "in": "header",
                    "required": True,
                    "schema": {"type": "string"},
                }
                for header in binding.required_headers
            ]
        return contract
    if edge.input_location is HttpInputLocation.BODY:
        return {"requestBody": _json_body(item)}
    if edge.input_location is HttpInputLocation.MULTIPART:
        contract: dict[str, Any] = {"requestBody": _multipart_body(item)}
        parameters = _multipart_path_parameters(item)
        if parameters:
            contract["parameters"] = parameters
        return contract
    if edge.input_location is HttpInputLocation.COMPOSITE:
        return _composite_contract(item)
    contract = {"parameters": _parameters(item)}
    if edge.input_location is HttpInputLocation.QUERY:
        contract.update(_query_limits(item))
    return contract


def _composite_contract(item: CompiledHttpOperation) -> dict[str, Any]:
    binding = item.definition.composite_binding
    assert binding is not None
    contract: dict[str, Any] = {}
    if binding.body_field is not None:
        contract["requestBody"] = _json_body(item, binding.body_field)
    parameters = _parameters(item)
    if parameters:
        contract["parameters"] = parameters
    if binding.query_field is not None:
        contract.update(_query_limits(item))
    return contract


def _query_limits(item: CompiledHttpOperation) -> dict[str, Any]:
    plan = cast(CompiledQueryPlan, item.query_plan)
    if not plan.fields:
        return {}
    return {
        "x-compiled-query-limits": {
            "maxValues": plan.max_values,
            "maxValueBytes": plan.max_value_bytes,
        }
    }


def _json_body(
    item: CompiledHttpOperation,
    field_name: str | None = None,
) -> dict[str, Any]:
    contract = item.operation.definition.input_contract
    if field_name is not None:
        model = cast(type[BaseModel], contract)
        contract = cast(type[BaseModel], model.model_fields[field_name].annotation)
    return {
        "required": True,
        "content": {"application/json": {"schema": {"$ref": _ref(contract)}}},
    }


def _multipart_body(item: CompiledHttpOperation) -> dict[str, Any]:
    binding = item.definition.multipart_binding
    assert binding is not None
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    properties: dict[str, Any] = {
        file.part_name: {
            "type": "string",
            "format": "binary",
            "x-compiled-max-bytes": file.max_bytes,
        }
        for file in binding.files
    }
    required = [file.part_name for file in binding.files]
    for field_name in binding.form_fields:
        field = contract.model_fields[field_name]
        name = wire_name(field_name, field)
        properties[name] = _field_schema(contract, field_name)
        if field.is_required():
            required.append(name)
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {key: properties[key] for key in sorted(properties)},
        "additionalProperties": False,
    }
    if required:
        schema["required"] = sorted(required)
    return {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": schema,
                "encoding": {
                    file.part_name: {"contentType": ", ".join(file.accepted_media_types)}
                    for file in binding.files
                },
            }
        },
    }


def _multipart_path_parameters(item: CompiledHttpOperation) -> list[dict[str, Any]]:
    binding = item.definition.multipart_binding
    assert binding is not None
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    return _path_parameters(item, contract, binding.path_fields)


def _parameters(item: CompiledHttpOperation) -> list[dict[str, Any]]:
    contract = cast(type[BaseModel], item.operation.definition.input_contract)
    edge = item.definition
    if edge.input_location is HttpInputLocation.COMPOSITE:
        binding = edge.composite_binding
        assert binding is not None
        parameters = _path_parameters(item, contract, binding.path_fields)
        if binding.query_field is not None:
            parameters.extend(_query_parameters(item))
        return parameters
    if edge.input_location is HttpInputLocation.QUERY:
        return _query_parameters(item)
    if edge.input_location is HttpInputLocation.MULTIPART:
        return _multipart_path_parameters(item)
    parameters = _model_parameters(contract, "path")
    if {parameter["name"] for parameter in parameters} != path_parameters(edge.path):
        raise ValueError(f"{edge.operation_id}: path parameters and input fields diverged")
    return parameters


def _query_parameters(item: CompiledHttpOperation) -> list[dict[str, Any]]:
    plan = cast(CompiledQueryPlan, item.query_plan)
    parameters: list[dict[str, Any]] = []
    for field in plan.fields:
        model_field = plan.contract.model_fields[field.field_name]
        parameter: dict[str, Any] = {
            "name": field.wire_name,
            "in": "query",
            "required": model_field.is_required(),
            "explode": True,
        }
        if field.kind is QueryValueKind.OBJECT:
            nested = field.nested_contract
            assert nested is not None
            parameter.update(style="deepObject", schema={"$ref": _ref(nested)})
        else:
            parameter.update(
                style="form",
                schema=_field_schema(plan.contract, field.field_name),
            )
        parameters.append(parameter)
    return parameters


def _path_parameters(
    item: CompiledHttpOperation,
    contract: type[BaseModel],
    path_fields: tuple[str, ...],
) -> list[dict[str, Any]]:
    parameters = [
        {
            "name": wire_name(name, contract.model_fields[name]),
            "in": "path",
            "required": True,
            "schema": _field_schema(contract, name),
        }
        for name in sorted(path_fields)
    ]
    if {str(parameter["name"]) for parameter in parameters} != path_parameters(
        item.definition.path
    ):
        raise ValueError(
            f"{item.definition.operation_id}: path parameters and composite fields diverged"
        )
    return parameters


def _model_parameters(
    contract: type[BaseModel],
    location: str,
) -> list[dict[str, Any]]:
    return [
        {
            "name": name,
            "in": location,
            "required": location == "path" or field.is_required(),
            "schema": _field_schema(contract, field_name),
        }
        for name, field_name, field in sorted(
            (wire_name(field_name, field), field_name, field)
            for field_name, field in contract.model_fields.items()
        )
    ]


def _field_schema(contract: type[BaseModel], name: str) -> dict[str, Any]:
    field = contract.model_fields[name]
    wire = wire_name(name, field)
    schema = _model_json_schema(contract)
    field_schema = schema.get("properties", {}).get(wire, {})
    return {key: field_schema[key] for key in sorted(field_schema)}


@cache
def _model_json_schema(contract: type[BaseModel]) -> dict[str, Any]:
    return contract.model_json_schema(ref_template=_REF_TEMPLATE, by_alias=True)


def _ref(contract: type[object]) -> str:
    return _REF_TEMPLATE.format(model=contract.__name__)


__all__ = ["request_contract"]
