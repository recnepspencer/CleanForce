"""Compile-time checks for multipart inputs and binary success responses."""

from __future__ import annotations

from pathlib import Path
from types import UnionType
from typing import BinaryIO, Union, get_args, get_origin, get_type_hints

from pydantic import BaseModel

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.definitions import (
    HttpFileBinding,
    HttpInputLocation,
    HttpMethod,
    HttpMultipartBinding,
    HttpOperationDefinition,
)
from backend_platform.http.paths import path_parameters


def representation_diagnostics(
    edge: HttpOperationDefinition,
    input_contract: type[object],
    output_contract: type[object],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics = list(_multipart_diagnostics(edge, input_contract))
    diagnostics.extend(_binary_diagnostics(edge, output_contract))
    diagnostics.extend(_stream_diagnostics(edge, output_contract))
    if edge.binary_response is not None and edge.file_response is not None:
        diagnostics.append(
            _diagnostic(
                "http.success_representation_ambiguous",
                edge,
                "choose buffered binary or bounded file streaming, not both",
            )
        )
    return tuple(diagnostics)


def _multipart_diagnostics(
    edge: HttpOperationDefinition,
    contract: type[object],
) -> tuple[CompilationDiagnostic, ...]:
    binding = edge.multipart_binding
    if edge.input_location is not HttpInputLocation.MULTIPART:
        if binding is None:
            return ()
        return (
            _diagnostic(
                "http.multipart_binding_unexpected",
                edge,
                "multipart binding requires multipart input",
            ),
        )
    if binding is None:
        return (
            _diagnostic(
                "http.multipart_binding_missing", edge, "multipart input requires a binding"
            ),
        )
    if edge.method is HttpMethod.GET:
        return (_diagnostic("http.get_body_forbidden", edge, "GET input cannot be multipart"),)
    if not issubclass(contract, BaseModel):
        return ()
    return _multipart_contract_diagnostics(edge, contract, binding)


def _multipart_contract_diagnostics(
    edge: HttpOperationDefinition,
    contract: type[BaseModel],
    binding: HttpMultipartBinding,
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    names = [item.part_name for item in binding.files]
    if not binding.files:
        diagnostics.append(
            _diagnostic("http.multipart_file_missing", edge, "at least one file part is required")
        )
    if len(names) != len(set(names)):
        diagnostics.append(
            _diagnostic("http.multipart_part_duplicate", edge, "file part names must be unique")
        )
    bound_fields = [*binding.path_fields, *binding.form_fields]
    for file in binding.files:
        diagnostics.extend(_file_diagnostics(edge, contract, file))
        bound_fields.extend(
            name
            for name in (file.content_field, file.content_type_field, file.filename_field)
            if name is not None
        )
    if len(bound_fields) != len(set(bound_fields)):
        diagnostics.append(
            _diagnostic("http.multipart_field_duplicate", edge, "input fields may be bound once")
        )
    path_names = {name for name in binding.path_fields}
    if path_names != path_parameters(edge.path):
        diagnostics.append(
            _diagnostic(
                "http.multipart_path_contract_mismatch",
                edge,
                "multipart path fields must exactly match route placeholders",
            )
        )
    if set(bound_fields) != set(contract.model_fields):
        diagnostics.append(
            _diagnostic(
                "http.multipart_binding_incomplete",
                edge,
                "multipart binding must cover every input field exactly once",
            )
        )
    for name in binding.form_fields:
        field = contract.model_fields.get(name)
        supported = (str, int, float, bool)
        if field is not None and not any(
            _base_type(field.annotation) is scalar for scalar in supported
        ):
            diagnostics.append(
                _diagnostic(
                    "http.multipart_form_type_unsupported",
                    edge,
                    f"form field {name!r} must be a scalar",
                )
            )
    return tuple(diagnostics)


def _file_diagnostics(
    edge: HttpOperationDefinition,
    contract: type[BaseModel],
    file: HttpFileBinding,
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    expected = (
        (file.content_field, bytes, True),
        (file.content_type_field, str, True),
        (file.filename_field, str, False),
    )
    for name, annotation, required in expected:
        if name is None:
            continue
        field = contract.model_fields.get(name)
        if (
            field is None
            or _base_type(field.annotation) is not annotation
            or (required and not field.is_required())
        ):
            diagnostics.append(
                _diagnostic(
                    "http.multipart_field_type_mismatch",
                    edge,
                    f"{name!r} must be required {annotation.__name__}"
                    if required
                    else f"{name!r} must be {annotation.__name__}",
                )
            )
    if file.max_bytes <= 0:
        diagnostics.append(
            _diagnostic("http.multipart_bound_invalid", edge, "file max_bytes must be positive")
        )
    if not _valid_media_types(file.accepted_media_types):
        diagnostics.append(
            _diagnostic(
                "http.multipart_media_types_invalid",
                edge,
                "accepted media types must be unique lowercase type/subtype values",
            )
        )
    return tuple(diagnostics)


def _binary_diagnostics(
    edge: HttpOperationDefinition,
    contract: type[object],
) -> tuple[CompilationDiagnostic, ...]:
    response = edge.binary_response
    if response is None or not issubclass(contract, BaseModel):
        return ()
    diagnostics: list[CompilationDiagnostic] = []
    expected = (
        (response.content_field, bytes, False),
        (response.content_type_field, str, False),
        (response.filename_field, str, True),
    )
    for name, annotation, permits_optional in expected:
        if name is None:
            continue
        field = contract.model_fields.get(name)
        annotation_matches = (
            _base_type(field.annotation) is annotation
            if permits_optional and field is not None
            else field is not None and field.annotation is annotation
        )
        if not annotation_matches:
            diagnostics.append(
                _diagnostic(
                    "http.binary_field_type_mismatch",
                    edge,
                    f"{name!r} must be {annotation.__name__}",
                )
            )
    if response.max_bytes <= 0:
        diagnostics.append(
            _diagnostic("http.binary_bound_invalid", edge, "response max_bytes must be positive")
        )
    if not _valid_media_types(response.media_types):
        diagnostics.append(
            _diagnostic(
                "http.binary_media_types_invalid",
                edge,
                "response media types must be unique lowercase type/subtype values",
            )
        )
    return tuple(diagnostics)


def _stream_diagnostics(
    edge: HttpOperationDefinition,
    contract: type[object],
) -> tuple[CompilationDiagnostic, ...]:
    response = edge.file_response
    if response is None:
        return ()
    annotations = get_type_hints(contract)
    required = {"content", "filename", "content_type", "as_attachment"}
    diagnostics: list[CompilationDiagnostic] = []
    if not required <= set(annotations):
        diagnostics.append(
            _diagnostic(
                "http.file_contract_invalid",
                edge,
                "file output requires content, filename, content_type, and as_attachment fields",
            )
        )
    else:
        content_members = set(get_args(annotations["content"])) or {annotations["content"]}
        if not {bytes, Path} <= content_members or BinaryIO not in content_members:
            diagnostics.append(
                _diagnostic(
                    "http.file_contract_invalid",
                    edge,
                    "file content must admit bytes, Path, and BinaryIO",
                )
            )
        if not _is_optional(annotations["filename"], str):
            diagnostics.append(
                _diagnostic("http.file_contract_invalid", edge, "filename must be optional str")
            )
        if not _is_optional(annotations["content_type"], str):
            diagnostics.append(
                _diagnostic("http.file_contract_invalid", edge, "content_type must be optional str")
            )
        if annotations["as_attachment"] is not bool:
            diagnostics.append(
                _diagnostic("http.file_contract_invalid", edge, "as_attachment must be bool")
            )
    if response.max_bytes <= 0:
        diagnostics.append(
            _diagnostic("http.file_bound_invalid", edge, "file max_bytes must be positive")
        )
    if not _valid_media_types(response.media_types):
        diagnostics.append(
            _diagnostic(
                "http.file_media_types_invalid",
                edge,
                "file media types must be unique lowercase type/subtype values",
            )
        )
    return tuple(diagnostics)


def _base_type(annotation: object) -> object:
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if origin in {Union, UnionType} and type(None) in arguments and len(arguments) == 2:
        return next(item for item in arguments if item is not type(None))
    return annotation


def _is_optional(annotation: object, expected: object) -> bool:
    arguments = get_args(annotation)
    return (
        get_origin(annotation) in {Union, UnionType}
        and type(None) in arguments
        and expected in arguments
    )


def _valid_media_types(values: tuple[str, ...]) -> bool:
    return (
        bool(values)
        and len(values) == len(set(values))
        and all(value == value.lower() and "/" in value and ";" not in value for value in values)
    )


def _diagnostic(
    code: str,
    edge: HttpOperationDefinition,
    message: str,
) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"http.{edge.operation_id}", message, edge.source)


__all__ = ["representation_diagnostics"]
