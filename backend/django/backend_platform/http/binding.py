"""Turning a framework request into the operation's declared input contract.

This is genuinely transport work — it synthesises the signature Ninja inspects
and reads the values back out — so it imports Ninja and lives on the adapter
side of the package. It is separate from `django.py` because route installation
and input binding fail for different reasons and grow at different rates: the
installer changes when routing changes, the binder changes whenever a new input
location is supported.

Nothing here decides what is valid. The compiler has already proved the contract
is schema-bearing and that path parameters match its fields; this module only
arranges for the framework to produce it.
"""

from __future__ import annotations

import inspect
from typing import cast

from django.http import HttpRequest
from pydantic import BaseModel, ValidationError

from backend_platform.http.binding_diagnostics import compiled_request_validation_problem
from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import CompiledHttpOperation, HttpInputLocation
from backend_platform.http.multipart_binding import bind_multipart
from backend_platform.http.query_encoding import CompiledQueryPlan, decode_query
from backend_platform.http.request_errors import RequestBindingError


def endpoint_signature(compiled: CompiledHttpOperation) -> inspect.Signature:
    parameters = [
        inspect.Parameter(
            "request", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=HttpRequest
        )
    ]
    parameters.extend(_input_parameters(compiled))
    return inspect.Signature(parameters, return_annotation=object)


def bound_payload(
    compiled: CompiledHttpOperation,
    request: HttpRequest,
    values: dict[str, object],
) -> object:
    location = compiled.definition.input_location
    if location is HttpInputLocation.BODY:
        return _json_body(compiled, request)
    if location is HttpInputLocation.QUERY:
        return _query_payload(compiled, request)
    if location is HttpInputLocation.MULTIPART:
        return bind_multipart(compiled, request)
    contract = cast(type[BaseModel], compiled.operation.definition.input_contract)
    try:
        if location is HttpInputLocation.COMPOSITE:
            binding = compiled.definition.composite_binding
            assert binding is not None
            payload = {
                wire_name(name, contract.model_fields[name]): values[
                    wire_name(name, contract.model_fields[name])
                ]
                for name in binding.path_fields
            }
            if binding.query_field is not None:
                payload[
                    wire_name(
                        binding.query_field,
                        contract.model_fields[binding.query_field],
                    )
                ] = _query_payload(compiled, request)
            if binding.body_field is not None:
                payload[
                    wire_name(
                        binding.body_field,
                        contract.model_fields[binding.body_field],
                    )
                ] = _json_body(compiled, request)
            return contract.model_validate(payload)
        return contract.model_validate(values)
    except ValidationError as error:
        problem = compiled_request_validation_problem(
            compiled,
            request,
            _pydantic_errors(error),
        )
        raise RequestBindingError(
            "request input does not satisfy its contract",
            problem=problem,
        ) from error


def endpoint_name(operation_id: str) -> str:
    return "compiled_" + "".join(
        character if character.isalnum() else "_" for character in operation_id
    )


def _input_parameters(compiled: CompiledHttpOperation) -> list[inspect.Parameter]:
    contract = compiled.operation.definition.input_contract
    location = compiled.definition.input_location
    if location is HttpInputLocation.BODY:
        return []
    if location is HttpInputLocation.QUERY:
        return []
    if location is HttpInputLocation.MULTIPART:
        return []
    model_contract = cast(type[BaseModel], contract)
    if location is HttpInputLocation.COMPOSITE:
        return _composite_parameters(compiled, model_contract)
    return [
        inspect.Parameter(
            name,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            default=inspect.Parameter.empty if field.is_required() else field.default,
            annotation=field.rebuild_annotation(),
        )
        for field_name, field in model_contract.model_fields.items()
        for name in (wire_name(field_name, field),)
    ]


def _composite_parameters(
    compiled: CompiledHttpOperation,
    contract: type[BaseModel],
) -> list[inspect.Parameter]:
    binding = compiled.definition.composite_binding
    assert binding is not None
    parameters = [
        inspect.Parameter(
            wire_name(name, contract.model_fields[name]),
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            annotation=contract.model_fields[name].rebuild_annotation(),
        )
        for name in binding.path_fields
    ]
    return parameters


def _json_body(
    compiled: CompiledHttpOperation,
    request: HttpRequest,
) -> BaseModel:
    outer_contract = cast(type[BaseModel], compiled.operation.definition.input_contract)
    contract: object = outer_contract
    if compiled.definition.input_location is HttpInputLocation.COMPOSITE:
        binding = compiled.definition.composite_binding
        assert binding is not None and binding.body_field is not None
        contract = outer_contract.model_fields[binding.body_field].annotation
    model_contract = cast(type[BaseModel], contract)
    try:
        return model_contract.model_validate_json(request.body)
    except ValidationError as error:
        problem = compiled_request_validation_problem(
            compiled,
            request,
            _pydantic_errors(error),
        )
        raise RequestBindingError(
            "request body does not satisfy its contract",
            problem=problem,
        ) from error


def _pydantic_errors(error: BaseException | None) -> tuple[dict[str, object], ...]:
    if not isinstance(error, ValidationError):
        return ()
    return cast(
        tuple[dict[str, object], ...],
        tuple(
            error.errors(
                include_url=False,
                include_context=False,
                include_input=False,
            )
        ),
    )


def _prefix_errors(
    errors: tuple[dict[str, object], ...],
    prefix: str,
) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            **error,
            "loc": (
                prefix,
                *cast(
                    tuple[object, ...] | list[object],
                    error.get("loc", ()),
                ),
            ),
        }
        for error in errors
    )


def _query_payload(
    compiled: CompiledHttpOperation,
    request: HttpRequest,
) -> BaseModel:
    plan = cast(CompiledQueryPlan, compiled.query_plan)
    entries = tuple((name, tuple(values)) for name, values in request.GET.lists())
    try:
        return decode_query(plan, entries)
    except RequestBindingError as error:
        if error.problem is not None:
            raise
        errors = _pydantic_errors(error.__cause__)
        if compiled.definition.input_location is HttpInputLocation.COMPOSITE:
            errors = _prefix_errors(errors, "query")
        problem = compiled_request_validation_problem(
            compiled,
            request,
            errors,
            message=str(error),
        )
        raise RequestBindingError(str(error), problem=problem) from error


__all__ = ["RequestBindingError", "bound_payload", "endpoint_name", "endpoint_signature"]
