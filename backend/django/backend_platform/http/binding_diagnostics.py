"""One value-safe diagnostic path for compiled HTTP input binding."""

from __future__ import annotations

from typing import cast

from django.http import HttpRequest
from pydantic import BaseModel

from backend_platform.http.definitions import CompiledHttpOperation
from backend_platform.request_diagnostics import (
    RequestValidationIssue,
    RequestValidationProblem,
    build_structural_validation_problem,
    contract_shape,
    multipart_shape,
    request_location_shape,
    request_path_template,
    request_validation_issue,
)


def compiled_request_validation_problem(
    compiled: CompiledHttpOperation,
    request: HttpRequest,
    errors: tuple[dict[str, object], ...] = (),
    *,
    message: str | None = None,
) -> RequestValidationProblem:
    """Derive sent/expected shapes from one compiled edge and one request."""

    location = str(compiled.definition.input_location.value)
    locations = _composite_locations(compiled, errors) if location == "composite" else (location,)
    sent: dict[str, dict[str, str]] = {}
    expected: dict[str, dict[str, str]] = {}
    issues: list[RequestValidationIssue] = []
    for item_location in locations:
        sent_shape, expected_shape = _compiled_location_shapes(
            compiled,
            request,
            item_location,
        )
        if sent_shape:
            sent[item_location] = sent_shape
        expected[item_location] = expected_shape
        matching = tuple(
            _compiled_error(item, compiled, item_location)
            for item in errors
            if _compiled_error_location(compiled, item) == item_location
        )
        issues.extend(request_validation_issue(item, location=item_location) for item in matching)
        if not matching and message is not None:
            issues.append(
                RequestValidationIssue(
                    path=item_location,
                    kind="request_binding_failed",
                    message=message,
                )
            )
    return build_structural_validation_problem(
        method=request.method or "",
        path=request_path_template(request),
        sent=sent,
        expected=expected,
        issues=tuple(issues),
    )


def _compiled_location_shapes(
    compiled: CompiledHttpOperation,
    request: HttpRequest,
    location: str,
) -> tuple[dict[str, str], dict[str, str]]:
    contract = cast(type[BaseModel], compiled.operation.definition.input_contract)
    if compiled.definition.input_location.value != "composite":
        if location == "multipart":
            binding = compiled.definition.multipart_binding
            if binding is not None:
                expected: dict[str, str] = {}
                for name in binding.form_fields:
                    expected.update(_fields_shape(contract, (name,)))
                expected.update({item.part_name: "file" for item in binding.files})
                return multipart_shape(request), expected
        return request_location_shape(request, location), contract_shape(contract)
    binding = compiled.definition.composite_binding
    if binding is None:
        return request_location_shape(request, location), contract_shape(contract)
    if location == "path":
        return request_location_shape(request, "path"), _fields_shape(
            contract,
            binding.path_fields,
        )
    if location == "query" and binding.query_field is not None:
        return request_location_shape(request, "query"), _field_shape(
            contract,
            binding.query_field,
        )
    if location == "body" and binding.body_field is not None:
        return request_location_shape(request, "body"), _field_shape(
            contract,
            binding.body_field,
            nested=True,
        )
    return request_location_shape(request, location), contract_shape(contract)


def _composite_locations(
    compiled: CompiledHttpOperation,
    errors: tuple[dict[str, object], ...],
) -> tuple[str, ...]:
    binding = compiled.definition.composite_binding
    if binding is None:
        return ("body",)
    locations: list[str] = []
    if binding.path_fields:
        locations.append("path")
    if binding.query_field is not None:
        locations.append("query")
    if binding.body_field is not None:
        locations.append("body")
    for error in errors:
        location = _compiled_error_location(compiled, error)
        if location not in locations:
            locations.append(location)
    return tuple(locations) or ("body",)


def _compiled_error_location(
    compiled: CompiledHttpOperation,
    error: dict[str, object],
) -> str:
    location = str(compiled.definition.input_location.value)
    if location != "composite":
        return location
    raw = error.get("loc", ())
    entries = (
        tuple(cast(tuple[object, ...] | list[object], raw))
        if isinstance(raw, (tuple, list))
        else ()
    )
    if entries and str(entries[0]) in {"path", "query", "body", "multipart"}:
        return str(entries[0])
    binding = compiled.definition.composite_binding
    if binding is not None and entries:
        first = str(entries[0])
        if first in binding.path_fields:
            return "path"
        if first == binding.query_field:
            return "query"
    return "body"


def _compiled_error(
    error: dict[str, object],
    compiled: CompiledHttpOperation,
    location: str,
) -> dict[str, object]:
    raw = error.get("loc", ())
    entries = (
        list(cast(tuple[object, ...] | list[object], raw)) if isinstance(raw, (tuple, list)) else []
    )
    if entries and str(entries[0]) in {"path", "query", "body", "multipart"}:
        entries = entries[1:]
    elif compiled.definition.input_location.value == "composite":
        binding = compiled.definition.composite_binding
        if (
            location == "body"
            and binding is not None
            and binding.body_field is not None
            and entries
            and str(entries[0]) == binding.body_field
        ):
            entries = entries[1:]
    normalized = dict(error)
    normalized["loc"] = (location, *entries)
    return normalized


def _fields_shape(contract: type[BaseModel], names: tuple[str, ...]) -> dict[str, str]:
    rendered = contract_shape(contract)
    aliases = tuple(
        contract.model_fields[name].alias or name for name in names if name in contract.model_fields
    )
    return {
        key: value
        for key, value in rendered.items()
        if any(key == alias or key.startswith(f"{alias}.") for alias in aliases)
    }


def _field_shape(
    contract: type[BaseModel],
    name: str,
    *,
    nested: bool = False,
) -> dict[str, str]:
    rendered = _fields_shape(contract, (name,))
    if not nested:
        return rendered
    alias = contract.model_fields[name].alias or name
    return {key.removeprefix(f"{alias}."): value for key, value in rendered.items() if key != alias}


__all__ = ["compiled_request_validation_problem"]
