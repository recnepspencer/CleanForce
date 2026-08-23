"""Render a typed operation result as the compiled bounded binary response."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import BinaryIO, cast

from django.http import FileResponse, HttpResponse
from django.utils.http import content_disposition_header
from pydantic import BaseModel

from backend_platform.http.definitions import CompiledHttpOperation


class BinaryResponseInvalid(ValueError):
    """The handler result did not satisfy the edge's binary representation."""


def render_binary_success(
    compiled: CompiledHttpOperation,
    value: BaseModel,
) -> HttpResponse:
    definition = compiled.definition.binary_response
    assert definition is not None
    content = getattr(value, definition.content_field)
    media_type = getattr(value, definition.content_type_field)
    filename = (
        getattr(value, definition.filename_field) if definition.filename_field is not None else None
    )
    if not isinstance(content, bytes) or len(content) > definition.max_bytes:
        raise BinaryResponseInvalid("binary content exceeds or violates its compiled contract")
    if not isinstance(media_type, str) or media_type not in definition.media_types:
        raise BinaryResponseInvalid("binary content type violates its compiled contract")
    if filename is not None and not isinstance(filename, str):
        raise BinaryResponseInvalid("binary filename violates its compiled contract")
    response = HttpResponse(
        content,
        status=compiled.definition.success_status,
        content_type=media_type,
    )
    disposition = content_disposition_header(
        definition.disposition.value == "attachment",
        filename or "",
    )
    if disposition is not None:
        response.headers["Content-Disposition"] = disposition
    return response


def render_file_success(
    compiled: CompiledHttpOperation,
    value: object,
) -> FileResponse:
    definition = compiled.definition.file_response
    assert definition is not None
    content = getattr(value, "content", None)
    filename = getattr(value, "filename", None)
    media_type = getattr(value, "content_type", None)
    as_attachment = getattr(value, "as_attachment", True)
    file_like = _bounded_file(content, definition.max_bytes)
    if media_type is None and len(definition.media_types) == 1:
        media_type = definition.media_types[0]
    if not isinstance(media_type, str) or media_type not in definition.media_types:
        raise BinaryResponseInvalid("file content type violates its compiled contract")
    if filename is not None and not isinstance(filename, str):
        raise BinaryResponseInvalid("file filename violates its compiled contract")
    if not isinstance(as_attachment, bool):
        raise BinaryResponseInvalid("file disposition violates its compiled contract")
    return FileResponse(
        file_like,
        status=compiled.definition.success_status,
        as_attachment=bool(as_attachment),
        filename=filename or "",
        content_type=media_type,
    )


def _bounded_file(content: object, maximum: int) -> BinaryIO:
    if isinstance(content, bytes):
        if len(content) > maximum:
            raise BinaryResponseInvalid("file content exceeds its compiled bound")
        return BytesIO(content)
    if isinstance(content, Path):
        if content.stat().st_size > maximum:
            raise BinaryResponseInvalid("file content exceeds its compiled bound")
        return content.open("rb")
    if hasattr(content, "seek") and hasattr(content, "tell") and hasattr(content, "read"):
        stream = cast(BinaryIO, content)
        current = stream.tell()
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(current)
        if size > maximum:
            raise BinaryResponseInvalid("file content exceeds its compiled bound")
        return stream
    raise BinaryResponseInvalid("file content must be bytes, Path, or a seekable binary stream")


__all__ = ["BinaryResponseInvalid", "render_binary_success", "render_file_success"]
