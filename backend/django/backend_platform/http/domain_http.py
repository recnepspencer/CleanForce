"""Admit one domain's exact, closed HTTP exposure decisions."""

from __future__ import annotations

from dataclasses import replace

from backend_platform.application.definitions import DomainDefinition
from backend_platform.http.definitions import HttpOperationDefinition, UnexposedOperation


def admitted_http_operations(
    domain: DomainDefinition,
    operations: tuple[HttpOperationDefinition, ...],
    tags: tuple[str, ...],
    unexposed: tuple[UnexposedOperation, ...],
) -> tuple[HttpOperationDefinition, ...]:
    normalized = tuple(_with_domain_tags(edge, tags) for edge in operations)
    admitted = {id(operation): operation for operation in domain.operations}
    for edge in normalized:
        operation = edge.operation_definition
        if operation is None or id(operation) not in admitted:
            raise ValueError(
                f"HTTP edge {edge.operation_id!r} must reference the exact operation "
                f"admitted by domain {domain.domain_id!r}"
            )
    for decision in unexposed:
        operation = decision.operation_definition
        if operation is None or id(operation) not in admitted:
            raise ValueError(
                f"unexposed decision {decision.operation_id!r} must reference the "
                "exact operation admitted by its domain"
            )
    _require_exact_coverage(domain, normalized, unexposed)
    return normalized


def _require_exact_coverage(
    domain: DomainDefinition,
    operations: tuple[HttpOperationDefinition, ...],
    unexposed: tuple[UnexposedOperation, ...],
) -> None:
    occurrences = [
        id(edge.operation_definition)
        for edge in operations
        if edge.operation_definition is not None
    ]
    occurrences.extend(
        id(decision.operation_definition)
        for decision in unexposed
        if decision.operation_definition is not None
    )
    if len(occurrences) != len(set(occurrences)):
        raise ValueError("each domain operation needs exactly one HTTP exposure decision")
    exposed = {edge.operation_id for edge in operations}
    excused = {item.operation_id for item in unexposed}
    expected = {operation.operation_id for operation in domain.operations}
    if exposed & excused:
        raise ValueError("an operation cannot be both exposed and unexposed")
    if exposed | excused != expected:
        missing = sorted(expected - exposed - excused)
        extra = sorted((exposed | excused) - expected)
        raise ValueError(f"domain HTTP coverage mismatch: missing={missing!r}, extra={extra!r}")


def _with_domain_tags(
    edge: HttpOperationDefinition,
    tags: tuple[str, ...],
) -> HttpOperationDefinition:
    if edge.tags:
        raise ValueError(f"HTTP edge {edge.operation_id!r} must not repeat domain-owned tags")
    if not tags:
        return edge
    return replace(
        edge,
        operation=edge.operation_definition,
        operation_id="",
        tags=tags,
    )


__all__ = ["admitted_http_operations"]
