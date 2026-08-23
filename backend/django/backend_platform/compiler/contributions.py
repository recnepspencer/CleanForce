from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from backend_platform.application.contributions import (
    AdapterSetDefinition,
    NativeDomainContribution,
    declared_adapter_bindings,
)
from backend_platform.application.definitions import AdapterBinding, DomainDefinition
from backend_platform.application.semantics import ProviderSemanticIdentity

if TYPE_CHECKING:
    from backend_platform.http.definitions import HttpOperationDefinition, UnexposedOperation


def contribution_domains(
    contributions: tuple[NativeDomainContribution, ...],
) -> tuple[DomainDefinition, ...]:
    _require_unique_domains(contributions)
    return tuple(item.domain for item in contributions)


def contribution_http_operations(
    contributions: tuple[NativeDomainContribution, ...],
) -> tuple[HttpOperationDefinition, ...]:
    _require_unique_domains(contributions)
    return tuple(edge for contribution in contributions for edge in contribution.http.operations)


def contribution_unexposed_operations(
    contributions: tuple[NativeDomainContribution, ...],
) -> tuple[UnexposedOperation, ...]:
    _require_unique_domains(contributions)
    return tuple(
        decision for contribution in contributions for decision in contribution.http.unexposed
    )


def contribution_adapter_sets(
    contributions: tuple[NativeDomainContribution, ...],
) -> tuple[AdapterSetDefinition, ...]:
    _require_unique_domains(contributions)
    return tuple(item.adapters for item in contributions)


def contribution_adapter_bindings(
    contributions: tuple[NativeDomainContribution, ...],
    identities: Mapping[str, ProviderSemanticIdentity],
) -> tuple[AdapterBinding, ...]:
    return declared_adapter_bindings(
        contribution_adapter_sets(contributions),
        identities,
    )


def _require_unique_domains(
    contributions: tuple[NativeDomainContribution, ...],
) -> None:
    identities = tuple(item.domain.domain_id for item in contributions)
    if len(set(identities)) != len(identities):
        raise ValueError("a native domain may be contributed exactly once")


__all__ = [
    "contribution_adapter_bindings",
    "contribution_adapter_sets",
    "contribution_domains",
    "contribution_http_operations",
    "contribution_unexposed_operations",
]
