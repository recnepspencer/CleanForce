"""Render platform response artifacts through the Django Ninja transport."""

from __future__ import annotations

from collections.abc import Iterable
from io import BytesIO
from pathlib import Path
from typing import Any, BinaryIO, TypeVar, cast

from django.http import FileResponse, HttpResponse
from ninja.responses import Status

from backend_platform.api import response_artifacts as _response_artifacts
from backend_platform.operations.contracts import OperationResult
from backend_platform.resources.contracts import ResourceContract
from backend_platform.vocabulary import ResourceKey

PayloadT = TypeVar("PayloadT")
ResourceT = TypeVar("ResourceT", bound=ResourceContract[Any])


def render_resource_response(
    artifact: _response_artifacts.ResourceResponseArtifact[PayloadT],
) -> PayloadT:
    return artifact.payload


def render_resource_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceT:
    return render_resource_response(
        _response_artifacts.resource_response_as(resource_type, source, resource_key=resource_key)
    )


def resource_from(
    result_or_source: object,
    resource_type: type[ResourceT],
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceT:
    return render_resource_as(
        resource_type,
        _unwrap_operation_payload(result_or_source),
        resource_key=resource_key,
    )


def render_collection_response(
    artifact: _response_artifacts.ResourceResponseArtifact[tuple[PayloadT, ...]],
) -> list[PayloadT]:
    return list(artifact.payload)


def render_collection_as(
    resource_type: type[ResourceT],
    sources: Iterable[object],
    *,
    resource_key: str | ResourceKey | None = None,
) -> list[ResourceT]:
    return render_collection_response(
        _response_artifacts.collection_response_as(
            resource_type, sources, resource_key=resource_key
        )
    )


def collection_from(
    result_or_sources: object,
    resource_type: type[ResourceT],
) -> tuple[ResourceT, ...]:
    return resource_type.collection(
        cast(Iterable[object], _unwrap_operation_payload(result_or_sources))
    )


def render_status_resource_response(
    artifact: _response_artifacts.ResourceResponseArtifact[PayloadT],
) -> Status[PayloadT]:
    return Status(artifact.status_code, artifact.payload)


def render_created_resource_response(
    artifact: _response_artifacts.ResourceResponseArtifact[PayloadT],
) -> Status[PayloadT]:
    return render_status_resource_response(artifact)


def render_created_resource_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> Status[ResourceT]:
    return render_created_resource_response(
        _response_artifacts.created_resource_response_as(
            resource_type, source, resource_key=resource_key
        )
    )


def created_from(
    result_or_source: object,
    resource_type: type[ResourceT],
    *,
    resource_key: str | ResourceKey | None = None,
) -> Status[ResourceT]:
    return render_created_resource_as(
        resource_type,
        _unwrap_operation_payload(result_or_source),
        resource_key=resource_key,
    )


def render_accepted_resource_response(
    artifact: _response_artifacts.ResourceResponseArtifact[PayloadT],
) -> Status[PayloadT]:
    return render_status_resource_response(artifact)


def render_accepted_resource_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> Status[ResourceT]:
    return render_accepted_resource_response(
        _response_artifacts.accepted_resource_response_as(
            resource_type, source, resource_key=resource_key
        )
    )


def accepted_from(
    result_or_source: object,
    resource_type: type[ResourceT],
    *,
    resource_key: str | ResourceKey | None = None,
) -> Status[ResourceT]:
    return render_accepted_resource_as(
        resource_type,
        _unwrap_operation_payload(result_or_source),
        resource_key=resource_key,
    )


def render_operation_resource(
    operation: OperationResult[object],
    *,
    resource_type: type[ResourceT] | None = None,
    resource_key: str | ResourceKey | None = None,
) -> object:
    artifact = _response_artifacts.resource_response_from_operation(
        operation,
        resource_type=resource_type,
        resource_key=resource_key,
    )
    if artifact.is_collection:
        if artifact.status_code == 200:
            return render_collection_response(artifact)
        return render_status_resource_response(artifact)
    if artifact.status_code == 200:
        return render_resource_response(artifact)
    return render_status_resource_response(artifact)


def render_optional_resource_response(
    artifact: _response_artifacts.OptionalResourceResponseArtifact[PayloadT],
) -> PayloadT | Status[PayloadT] | HttpResponse:
    if artifact.payload is None:
        return render_no_content_response(
            _response_artifacts.NoContentResponseArtifact(status_code=artifact.absent_status_code)
        )
    resource_artifact = _response_artifacts.ResourceResponseArtifact(
        resource_key=artifact.resource_key,
        payload=artifact.payload,
        status_code=artifact.status_code,
    )
    if artifact.status_code == 200:
        return render_resource_response(resource_artifact)
    return render_status_resource_response(resource_artifact)


def optional_from(
    result_or_source: object | None,
    resource_type: type[ResourceT],
    *,
    resource_key: str | ResourceKey | None = None,
    status_code: int = 200,
    absent_status_code: int = 204,
) -> ResourceT | Status[ResourceT] | HttpResponse:
    return render_optional_resource_response(
        _response_artifacts.optional_resource_response_as(
            resource_type,
            None if result_or_source is None else _unwrap_operation_payload(result_or_source),
            resource_key=resource_key,
            status_code=status_code,
            absent_status_code=absent_status_code,
        )
    )


def status_from(
    result_or_source: object,
    resource_type: type[ResourceT],
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceT:
    return render_resource_as(
        resource_type,
        _unwrap_operation_payload(result_or_source),
        resource_key=resource_key,
    )


def render_no_content_response(
    artifact: _response_artifacts.NoContentResponseArtifact | None = None,
) -> HttpResponse:
    response = HttpResponse(status=(artifact.status_code if artifact is not None else 204))
    response.content = b""
    return response


def render_file_response(artifact: _response_artifacts.FileResponseArtifact) -> FileResponse:
    file_like: BinaryIO
    if isinstance(artifact.content, Path):
        file_like = artifact.content.open("rb")
    elif isinstance(artifact.content, bytes):
        file_like = BytesIO(artifact.content)
    else:
        file_like = artifact.content
    response = FileResponse(
        file_like,
        as_attachment=artifact.as_attachment,
        filename=artifact.filename,
        content_type=artifact.content_type,
    )
    if artifact.content_type is not None:
        response["Content-Type"] = artifact.content_type
    return response


def render_resource(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> PayloadT:
    return render_resource_response(
        _response_artifacts.resource_response(payload, resource_key=resource_key)
    )


def render_collection(
    items: Iterable[PayloadT],
    *,
    resource_key: str | ResourceKey,
) -> list[PayloadT]:
    return render_collection_response(
        _response_artifacts.collection_response(items, resource_key=resource_key)
    )


def render_created_resource(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> Status[PayloadT]:
    return render_created_resource_response(
        _response_artifacts.created_resource_response(payload, resource_key=resource_key)
    )


def render_accepted_resource(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> Status[PayloadT]:
    return render_accepted_resource_response(
        _response_artifacts.accepted_resource_response(payload, resource_key=resource_key)
    )


def operation_response_contract(
    payload_type: object,
    *,
    include_ok: bool = True,
    include_created: bool = True,
    include_accepted: bool = True,
) -> dict[int, object]:
    contract: dict[int, object] = {}
    if include_ok:
        contract[200] = payload_type
    if include_created:
        contract[201] = payload_type
    if include_accepted:
        contract[202] = payload_type
    return contract


def response_contract(
    payload_type: object,
    *,
    status_code: int = 200,
) -> object:
    if status_code == 200:
        return payload_type
    return {status_code: payload_type}


def collection_response_contract(
    item_type: object,
    *,
    status_code: int = 200,
) -> object:
    return response_contract(list[item_type], status_code=status_code)


def render_no_content() -> HttpResponse:
    return render_no_content_response()


def render_file(
    content: Path | bytes | BinaryIO,
    *,
    resource_key: str | ResourceKey,
    filename: str | None = None,
    content_type: str | None = None,
    as_attachment: bool = True,
) -> FileResponse:
    return render_file_response(
        _response_artifacts.file_response(
            content,
            resource_key=resource_key,
            filename=filename,
            content_type=content_type,
            as_attachment=as_attachment,
        )
    )


def _unwrap_operation_payload(value: object) -> object:
    if isinstance(value, OperationResult):
        return value.payload
    return value


__all__ = [
    "accepted_from",
    "collection_from",
    "collection_response_contract",
    "created_from",
    "operation_response_contract",
    "optional_from",
    "render_accepted_resource",
    "render_accepted_resource_as",
    "render_accepted_resource_response",
    "render_collection",
    "render_collection_as",
    "render_collection_response",
    "render_created_resource",
    "render_created_resource_as",
    "render_created_resource_response",
    "render_file",
    "render_file_response",
    "render_no_content",
    "render_no_content_response",
    "render_operation_resource",
    "render_optional_resource_response",
    "render_resource",
    "render_resource_as",
    "render_resource_response",
    "render_status_resource_response",
    "resource_from",
    "response_contract",
    "status_from",
]
