"""API response artifacts and their constructors."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO, Generic, TypeVar

from backend_platform.operations.contracts import OperationResult
from backend_platform.resources.contracts import ResourceContract
from backend_platform.vocabulary import ResourceKey

PayloadT = TypeVar("PayloadT")
ResourceT = TypeVar("ResourceT", bound=ResourceContract[Any])


@dataclass(frozen=True, slots=True)
class ResourceResponseArtifact(Generic[PayloadT]):
    resource_key: str | ResourceKey
    payload: PayloadT
    status_code: int = 200
    is_collection: bool = False


@dataclass(frozen=True, slots=True)
class NoContentResponseArtifact:
    status_code: int = 204


@dataclass(frozen=True, slots=True)
class FileResponseArtifact:
    resource_key: str | ResourceKey
    content: Path | bytes | BinaryIO
    filename: str | None = None
    content_type: str | None = None
    as_attachment: bool = True


@dataclass(frozen=True, slots=True)
class OptionalResourceResponseArtifact(Generic[PayloadT]):
    resource_key: str | ResourceKey
    payload: PayloadT | None
    status_code: int = 200
    absent_status_code: int = 204


def _resolve_resource_key(
    *,
    resource_type: type[ResourceContract[Any]] | None = None,
    resource_key: str | ResourceKey | None = None,
) -> str | ResourceKey:
    if resource_key is not None:
        return resource_key
    if resource_type is None:
        raise TypeError("resource_type or resource_key must be provided.")
    return resource_type.declared_resource_key()


def resource_response(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> ResourceResponseArtifact[PayloadT]:
    return ResourceResponseArtifact(resource_key=resource_key, payload=payload)


def resource_response_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceResponseArtifact[ResourceT]:
    return resource_response(
        resource_type.make(source),
        resource_key=_resolve_resource_key(resource_type=resource_type, resource_key=resource_key),
    )


def created_resource_response(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> ResourceResponseArtifact[PayloadT]:
    return ResourceResponseArtifact(resource_key=resource_key, payload=payload, status_code=201)


def created_resource_response_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceResponseArtifact[ResourceT]:
    return created_resource_response(
        resource_type.make(source),
        resource_key=_resolve_resource_key(resource_type=resource_type, resource_key=resource_key),
    )


def accepted_resource_response(
    payload: PayloadT,
    *,
    resource_key: str | ResourceKey,
) -> ResourceResponseArtifact[PayloadT]:
    return ResourceResponseArtifact(resource_key=resource_key, payload=payload, status_code=202)


def accepted_resource_response_as(
    resource_type: type[ResourceT],
    source: object,
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceResponseArtifact[ResourceT]:
    return accepted_resource_response(
        resource_type.make(source),
        resource_key=_resolve_resource_key(resource_type=resource_type, resource_key=resource_key),
    )


def collection_response(
    items: Iterable[PayloadT],
    *,
    resource_key: str | ResourceKey,
) -> ResourceResponseArtifact[tuple[PayloadT, ...]]:
    return ResourceResponseArtifact(
        resource_key=resource_key,
        payload=tuple(items),
        is_collection=True,
    )


def collection_response_as(
    resource_type: type[ResourceT],
    sources: Iterable[object],
    *,
    resource_key: str | ResourceKey | None = None,
) -> ResourceResponseArtifact[tuple[ResourceT, ...]]:
    return collection_response(
        resource_type.collection(sources),
        resource_key=_resolve_resource_key(resource_type=resource_type, resource_key=resource_key),
    )


def resource_response_from_operation(
    operation: OperationResult[object],
    *,
    resource_type: type[ResourceT] | None = None,
    resource_key: str | ResourceKey | None = None,
) -> ResourceResponseArtifact[object]:
    resolved_resource_key = _resolve_resource_key(
        resource_type=resource_type,
        resource_key=resource_key if resource_key is not None else operation.resource_key,
    )
    payload = operation.payload
    is_collection = False
    if resource_type is None:
        is_collection = isinstance(payload, tuple) and all(
            isinstance(item, ResourceContract) for item in payload
        )
    elif isinstance(payload, (tuple, list)):
        payload = resource_type.collection(payload)
        is_collection = True
    else:
        payload = resource_type.make(payload)
    return ResourceResponseArtifact(
        resource_key=resolved_resource_key,
        payload=payload,
        status_code=operation.status_code,
        is_collection=is_collection,
    )


def optional_resource_response(
    payload: PayloadT | None,
    *,
    resource_key: str | ResourceKey,
    status_code: int = 200,
    absent_status_code: int = 204,
) -> OptionalResourceResponseArtifact[PayloadT]:
    return OptionalResourceResponseArtifact(
        resource_key=resource_key,
        payload=payload,
        status_code=status_code,
        absent_status_code=absent_status_code,
    )


def optional_resource_response_as(
    resource_type: type[ResourceT],
    source: object | None,
    *,
    resource_key: str | ResourceKey | None = None,
    status_code: int = 200,
    absent_status_code: int = 204,
) -> OptionalResourceResponseArtifact[ResourceT]:
    return optional_resource_response(
        None if source is None else resource_type.make(source),
        resource_key=_resolve_resource_key(resource_type=resource_type, resource_key=resource_key),
        status_code=status_code,
        absent_status_code=absent_status_code,
    )


def no_content_response() -> NoContentResponseArtifact:
    return NoContentResponseArtifact()


def file_response(
    content: Path | bytes | BinaryIO,
    *,
    resource_key: str | ResourceKey,
    filename: str | None = None,
    content_type: str | None = None,
    as_attachment: bool = True,
) -> FileResponseArtifact:
    return FileResponseArtifact(
        resource_key=resource_key,
        content=content,
        filename=filename,
        content_type=content_type,
        as_attachment=as_attachment,
    )


__all__ = [
    "FileResponseArtifact",
    "NoContentResponseArtifact",
    "OptionalResourceResponseArtifact",
    "ResourceResponseArtifact",
    "accepted_resource_response",
    "accepted_resource_response_as",
    "collection_response",
    "collection_response_as",
    "created_resource_response",
    "created_resource_response_as",
    "file_response",
    "no_content_response",
    "optional_resource_response",
    "optional_resource_response_as",
    "resource_response",
    "resource_response_as",
    "resource_response_from_operation",
]
