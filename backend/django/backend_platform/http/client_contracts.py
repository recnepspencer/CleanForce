"""Decide which contracts the generated client needs schemas for.

Response contracts are decoded, so every model reachable from a decodable
(non-binary) response body needs a schema. Request contracts are encoded
before the request is built, so every input of an encodable operation needs
one too. Multipart inputs are excluded (binary parts have no schema
spelling), as are signed-external operations (they emit no descriptor) and
binary success bodies (they arrive as ArrayBuffer, not JSON).

Collection is deterministic: reachable models are deduplicated by module and
qualified name and sorted, so the emitted artifact is stable across runs.
"""

from __future__ import annotations

from typing import get_args, get_origin

from pydantic import BaseModel

from backend_platform.http.definitions import CompiledHttpOperation, HttpInputLocation

# Input locations whose descriptors encode the input through its schema
# before building the request. Multipart carries binary parts and keeps the
# direct wire expression; signed-external operations emit no descriptor.
ENCODABLE_INPUT_LOCATIONS = frozenset(
    {
        HttpInputLocation.BODY,
        HttpInputLocation.QUERY,
        HttpInputLocation.PATH,
        HttpInputLocation.COMPOSITE,
    }
)


def _collect_reachable(
    roots: tuple[object, ...],
) -> tuple[type[BaseModel], ...]:
    found: dict[tuple[str, str], type[BaseModel]] = {}

    def collect(annotation: object) -> None:
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            key = (annotation.__module__, annotation.__qualname__)
            if key in found:
                return
            found[key] = annotation
            for field in annotation.model_fields.values():
                collect(field.annotation)
            return
        origin = get_origin(annotation)
        for argument in get_args(annotation) if origin is not None else ():
            collect(argument)

    for root in roots:
        collect(root)
    return tuple(
        sorted(found.values(), key=lambda item: (item.__name__, item.__module__, item.__qualname__))
    )


def collect_response_contracts(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[type[BaseModel], ...]:
    """Every model reachable from a decodable (non-binary) response."""

    roots: list[object] = []
    for item in operations:
        if item.definition.signed_external_binding is not None:
            continue
        binary = (
            item.definition.binary_response is not None or item.definition.file_response is not None
        )
        for status, contract in item.response_contracts:
            if contract is None:
                continue
            if binary and status == item.definition.success_status:
                continue
            roots.append(contract)
    return _collect_reachable(tuple(roots))


def collect_request_contracts(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[type[BaseModel], ...]:
    """Every model reachable from an input the descriptor encodes."""

    roots: list[object] = []
    for item in operations:
        if item.definition.signed_external_binding is not None:
            continue
        if item.definition.input_location not in ENCODABLE_INPUT_LOCATIONS:
            continue
        roots.append(item.operation.definition.input_contract)
    return _collect_reachable(tuple(roots))


def collect_schema_contracts(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[type[BaseModel], ...]:
    """Every model that needs a schema: decoded responses plus encoded inputs."""

    merged = {
        (contract.__module__, contract.__qualname__): contract
        for contract in collect_response_contracts(operations)
        + collect_request_contracts(operations)
    }
    return tuple(
        sorted(
            merged.values(), key=lambda item: (item.__name__, item.__module__, item.__qualname__)
        )
    )


__all__ = [
    "ENCODABLE_INPUT_LOCATIONS",
    "collect_request_contracts",
    "collect_response_contracts",
    "collect_schema_contracts",
]
