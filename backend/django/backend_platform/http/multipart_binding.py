"""Bounded multipart admission for a compiled HTTP edge."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import cast

from django.core.files.uploadedfile import UploadedFile
from django.http import HttpRequest
from pydantic import BaseModel, ValidationError

from backend_platform.http.binding_diagnostics import compiled_request_validation_problem
from backend_platform.http.contracts import wire_name
from backend_platform.http.definitions import CompiledHttpOperation
from backend_platform.http.request_errors import (
    RequestBindingError,
    RequestMediaTypeUnsupported,
    RequestPayloadTooLarge,
)


def bind_multipart(compiled: CompiledHttpOperation, request: HttpRequest) -> BaseModel:
    try:
        return _bind_multipart(compiled, request)
    except (RequestMediaTypeUnsupported, RequestPayloadTooLarge):
        raise
    except RequestBindingError as error:
        if error.problem is not None:
            raise
        raise RequestBindingError(
            str(error),
            problem=compiled_request_validation_problem(
                compiled,
                request,
                _pydantic_errors(error.__cause__),
                message=str(error),
            ),
        ) from error


def _bind_multipart(compiled: CompiledHttpOperation, request: HttpRequest) -> BaseModel:
    binding = compiled.definition.multipart_binding
    assert binding is not None
    contract = cast(type[BaseModel], compiled.operation.definition.input_contract)
    resolver_match = getattr(request, "resolver_match", None)
    raw_path_values: object = (
        getattr(resolver_match, "kwargs", {}) if resolver_match is not None else {}
    )
    path_values: Mapping[str, object] = (
        cast(Mapping[str, object], raw_path_values) if isinstance(raw_path_values, Mapping) else {}
    )
    payload: dict[str, object] = {}
    for name in binding.path_fields:
        value = path_values.get(name)
        if value is None:
            field = contract.model_fields.get(name)
            if field is not None:
                value = path_values.get(wire_name(name, field))
        if value is None:
            raise RequestBindingError(f"multipart path field {name!r} is missing")
        payload[wire_name(name, contract.model_fields[name])] = value
    allowed_parts = {item.part_name for item in binding.files}
    form_names = {
        wire_name(name, contract.model_fields[name]): name for name in binding.form_fields
    }
    if set(request.FILES) - allowed_parts:
        raise RequestBindingError("multipart request contains undeclared file parts")
    if set(request.POST) - set(form_names):
        raise RequestBindingError("multipart request contains undeclared form fields")
    for wire in form_names:
        values = request.POST.getlist(wire)
        if len(values) > 1:
            raise RequestBindingError("multipart scalar fields accept one value")
        if values:
            payload[wire] = values[0]
    for file_binding in binding.files:
        uploaded = request.FILES.getlist(file_binding.part_name)
        if len(uploaded) != 1:
            raise RequestBindingError(
                f"multipart part {file_binding.part_name!r} requires exactly one file"
            )
        file = uploaded[0]
        media_type = (file.content_type or "").split(";", 1)[0].strip().lower()
        if media_type not in file_binding.accepted_media_types:
            raise RequestMediaTypeUnsupported(media_type)
        payload[
            wire_name(
                file_binding.content_field,
                contract.model_fields[file_binding.content_field],
            )
        ] = _bounded_content(file, file_binding.max_bytes)
        if file_binding.content_type_field is not None:
            payload[
                wire_name(
                    file_binding.content_type_field,
                    contract.model_fields[file_binding.content_type_field],
                )
            ] = media_type
        if file_binding.filename_field is not None:
            payload[
                wire_name(
                    file_binding.filename_field,
                    contract.model_fields[file_binding.filename_field],
                )
            ] = file.name
    try:
        return contract.model_validate(payload)
    except ValidationError as error:
        raise RequestBindingError("multipart request does not satisfy its contract") from error


def _bounded_content(file: UploadedFile, maximum: int) -> bytes:
    content = bytearray()
    for chunk in cast(Iterator[bytes], file.chunks()):
        content.extend(chunk)
        if len(content) > maximum:
            raise RequestPayloadTooLarge(f"multipart file exceeds {maximum} bytes")
    return bytes(content)


def _pydantic_errors(error: BaseException | None) -> tuple[dict[str, object], ...]:
    if not isinstance(error, ValidationError):
        return ()
    return cast(
        tuple[dict[str, object], ...],
        tuple(error.errors(include_url=False, include_context=False, include_input=False)),
    )


__all__ = ["bind_multipart"]
