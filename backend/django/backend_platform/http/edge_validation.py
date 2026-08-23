"""Validate one HTTP edge against its compiled operation contracts."""

from __future__ import annotations

from typing import cast

from pydantic import BaseModel

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import (
    HttpCompositeBinding,
    HttpInputLocation,
    HttpMethod,
    HttpOperationDefinition,
)
from backend_platform.http.paths import normalize_path, path_parameters
from backend_platform.http.representation_validation import representation_diagnostics


def validate_edge(
    edge: HttpOperationDefinition,
    input_contract: type[object],
    output_contract: type[object],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    for label, contract in (("input", input_contract), ("output", output_contract)):
        if label == "output" and edge.file_response is not None:
            continue
        if not issubclass(contract, BaseModel):
            diagnostics.append(
                _diagnostic(f"http.{label}_schema_missing", edge, contract.__qualname__)
            )
    path = normalize_path(edge.path)
    if edge.path != path:
        diagnostics.append(_diagnostic("http.path_not_normalized", edge, path))
    if edge.input_location is HttpInputLocation.BODY and edge.method is HttpMethod.GET:
        diagnostics.append(
            _diagnostic(
                "http.get_body_forbidden",
                edge,
                "GET input must use query or path binding",
            )
        )
    if edge.input_location is HttpInputLocation.PATH and issubclass(input_contract, BaseModel):
        diagnostics.extend(_path_parameter_diagnostics(edge, input_contract, path))
    if edge.input_location in {HttpInputLocation.BODY, HttpInputLocation.QUERY}:
        diagnostics.extend(_unbound_path_diagnostics(edge, path))
    if edge.input_location is HttpInputLocation.MULTIPART:
        diagnostics.extend(_multipart_path_diagnostics(edge, input_contract, path))
    diagnostics.extend(_composite_binding_diagnostics(edge, input_contract, path))
    diagnostics.extend(representation_diagnostics(edge, input_contract, output_contract))
    if not 200 <= edge.success_status < 300:
        diagnostics.append(
            _diagnostic("http.success_status_invalid", edge, str(edge.success_status))
        )
    elif edge.success_status in {204, 205}:
        diagnostics.append(
            _diagnostic(
                "http.success_body_forbidden",
                edge,
                "output-bearing operations cannot use a no-content success status",
            )
        )
    return tuple(diagnostics)


def _composite_binding_diagnostics(
    edge: HttpOperationDefinition,
    input_contract: type[object],
    path: str,
) -> tuple[CompilationDiagnostic, ...]:
    binding = edge.composite_binding
    if edge.input_location is not HttpInputLocation.COMPOSITE:
        if binding is None:
            return ()
        return (
            _diagnostic(
                "http.composite_binding_unexpected",
                edge,
                "composite binding requires composite input location",
            ),
        )
    if binding is None:
        return (
            _diagnostic(
                "http.composite_binding_missing",
                edge,
                "composite input location requires a binding",
            ),
        )
    if not issubclass(input_contract, BaseModel):
        return ()
    fields = set(input_contract.model_fields)
    diagnostics = list(_binding_coverage_diagnostics(edge, binding, fields, path))
    diagnostics.extend(_member_schema_diagnostics(edge, binding, input_contract))
    return tuple(diagnostics)


def _binding_coverage_diagnostics(
    edge: HttpOperationDefinition,
    binding: HttpCompositeBinding,
    fields: set[str],
    path: str,
) -> tuple[CompilationDiagnostic, ...]:
    bound = tuple(
        item
        for item in (*binding.path_fields, binding.query_field, binding.body_field)
        if item is not None
    )
    diagnostics: list[CompilationDiagnostic] = []
    if len(bound) != len(set(bound)):
        diagnostics.append(
            _diagnostic(
                "http.composite_binding_duplicate",
                edge,
                "an input member may be bound to only one transport location",
            )
        )
    if set(bound) != fields:
        diagnostics.append(
            _diagnostic(
                "http.composite_binding_incomplete",
                edge,
                "composite binding must cover every input field exactly once",
            )
        )
    if set(binding.path_fields) != path_parameters(path):
        diagnostics.append(
            _diagnostic(
                "http.path_contract_mismatch",
                edge,
                "path parameters must exactly match composite path fields",
            )
        )
    if edge.method is HttpMethod.GET and binding.body_field is not None:
        diagnostics.append(
            _diagnostic(
                "http.get_body_forbidden",
                edge,
                "GET input cannot bind a body member",
            )
        )
    return tuple(diagnostics)


def _member_schema_diagnostics(
    edge: HttpOperationDefinition,
    binding: HttpCompositeBinding,
    input_contract: type[BaseModel],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    for field_name in (binding.query_field, binding.body_field):
        if field_name is None or field_name not in input_contract.model_fields:
            continue
        annotation = input_contract.model_fields[field_name].annotation
        if not isinstance(annotation, type) or not issubclass(annotation, BaseModel):
            diagnostics.append(
                _diagnostic(
                    "http.composite_member_schema_missing",
                    f"{edge.operation_id}.{field_name}",
                    "query and body members must be schema-bearing contracts",
                )
            )
    return tuple(diagnostics)


def _path_parameter_diagnostics(
    edge: HttpOperationDefinition,
    input_contract: type[object],
    path: str,
) -> tuple[CompilationDiagnostic, ...]:
    model_contract = cast(type[BaseModel], input_contract)
    fields = {wire_name(name, field) for name, field in model_contract.model_fields.items()}
    if fields == path_parameters(path):
        return ()
    return (
        _diagnostic(
            "http.path_contract_mismatch",
            edge,
            "path parameters must exactly match input fields",
        ),
    )


def _unbound_path_diagnostics(
    edge: HttpOperationDefinition,
    path: str,
) -> tuple[CompilationDiagnostic, ...]:
    parameters = path_parameters(path)
    if not parameters:
        return ()
    return (
        _diagnostic(
            "http.path_contract_mismatch",
            edge,
            f"{edge.input_location.value} input cannot bind path parameters {sorted(parameters)!r}",
            "use composite input and declare every placeholder in path_fields",
        ),
    )


def _multipart_path_diagnostics(
    edge: HttpOperationDefinition,
    input_contract: type[object],
    path: str,
) -> tuple[CompilationDiagnostic, ...]:
    binding = edge.multipart_binding
    if binding is None or not issubclass(input_contract, BaseModel):
        return ()
    fields = set(input_contract.model_fields)
    path_fields = set(binding.path_fields)
    diagnostics: list[CompilationDiagnostic] = []
    if not path_fields.issubset(fields):
        diagnostics.append(
            _diagnostic(
                "http.multipart_path_field_unknown",
                edge,
                "multipart path fields must name input contract fields",
            )
        )
    if path_fields != path_parameters(path):
        diagnostics.append(
            _diagnostic(
                "http.path_contract_mismatch",
                edge,
                "path parameters must exactly match multipart path_fields",
                "declare the route placeholders in multipart_binding.path_fields",
            )
        )
    return tuple(diagnostics)


def _diagnostic(
    code: str,
    location: str | HttpOperationDefinition,
    message: str,
    correction: str | None = None,
) -> CompilationDiagnostic:
    if isinstance(location, HttpOperationDefinition):
        return CompilationDiagnostic(
            code,
            f"http.{location.operation_id}",
            message,
            location.source,
            correction,
        )
    return CompilationDiagnostic(code, f"http.{location}", message, correction=correction)


__all__ = ["validate_edge"]
