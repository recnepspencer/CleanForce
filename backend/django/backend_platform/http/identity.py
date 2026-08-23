"""What makes two compiled APIs the same API.

A sealed constructor stops a `CompiledHttpApi` being fabricated from nothing.
Python's raw object machinery can still bypass an ordinary read-only surface,
so the artifact the installer receives could carry routes the compiler never
approved unless the installer independently verifies its attestation.

So the compiler stamps a digest of what it approved and the installer recomputes
it. Every fact the digest covers is one an installed route could otherwise
disagree with the compiler about: which application, which handler, which path,
which status, which contracts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import cast

from backend_platform.application.identity_session import cached_object_identity
from backend_platform.compiler import application_identity
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
    HttpBinaryResponse,
    HttpFileResponse,
    HttpMultipartBinding,
)
from backend_platform.http.query_encoding import CompiledQueryPlan


def http_api_identity(api: CompiledHttpApi) -> str:
    """The digest of what a compiled API means, computed before it is sealed."""

    return cached_object_identity(
        "compiled_http_api",
        api,
        lambda: _http_api_identity(api),
    )


def _http_api_identity(api: CompiledHttpApi) -> str:

    manifest = {
        "api_id": api.api_id,
        "application": application_identity(api.application),
        "context_factory": asdict(api.context_factory_identity),
        "openapi_sha256": hashlib.sha256(api.openapi_json.encode()).hexdigest(),
        "operations": tuple(_operation_manifest(item) for item in api.operations),
        "title": api.title,
        "typescript_sha256": hashlib.sha256(api.typescript_client.encode()).hexdigest(),
        "version": api.version,
    }
    encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def compiled_api_identity(api: CompiledHttpApi) -> str:
    """The same digest, recomputed from a compiled artifact that claims one."""

    return http_api_identity(api)


def _operation_manifest(item: CompiledHttpOperation) -> tuple[object, ...]:
    edge = item.definition
    operation = item.operation.definition
    return (
        edge.operation_id,
        edge.method.value,
        edge.path,
        edge.input_location.value,
        (
            None
            if edge.composite_binding is None
            else (
                edge.composite_binding.path_fields,
                edge.composite_binding.query_field,
                edge.composite_binding.body_field,
            )
        ),
        _multipart_identity(edge.multipart_binding),
        _binary_identity(edge.binary_response),
        _file_identity(edge.file_response),
        (item.query_plan.identity() if isinstance(item.query_plan, CompiledQueryPlan) else None),
        edge.retry.value,
        edge.success_status,
        edge.summary,
        edge.tags,
        _type_id(operation.handler),
        _type_id(operation.input_contract),
        _type_id(operation.output_contract),
        tuple((status, _type_id(contract)) for status, contract in item.response_contracts),
    )


def _multipart_identity(binding: object | None) -> object:
    if binding is None:
        return None
    return asdict(cast(HttpMultipartBinding, binding))


def _binary_identity(response: object | None) -> object:
    if response is None:
        return None
    return asdict(cast(HttpBinaryResponse, response))


def _file_identity(response: object | None) -> object:
    if response is None:
        return None
    return asdict(cast(HttpFileResponse, response))


def _type_id(value: object) -> str:
    return f"{getattr(value, '__module__', '')}.{getattr(value, '__qualname__', repr(value))}"
