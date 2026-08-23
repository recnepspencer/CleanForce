from __future__ import annotations

from dataclasses import dataclass

from backend_platform.application.definitions import (
    AdapterBinding,
    AuthorityDefinition,
    CapabilityDefinition,
    DomainDefinition,
    DurableInvariantDefinition,
    FeatureDefinition,
    ProjectionDefinition,
)
from backend_platform.authorization import AuthorizationPlanDefinition


@dataclass(frozen=True, slots=True)
class CompiledFeature:
    definition: FeatureDefinition
    enabled: bool


@dataclass(frozen=True, slots=True)
class CompiledDomain:
    definition: DomainDefinition
    authorities: tuple[AuthorityDefinition, ...]
    capabilities: tuple[CapabilityDefinition, ...]
    projections: tuple[ProjectionDefinition, ...]
    invariants: tuple[DurableInvariantDefinition, ...]
    features: tuple[CompiledFeature, ...]
    authorization_plans: tuple[AuthorizationPlanDefinition, ...]


@dataclass(frozen=True, slots=True)
class CompiledApplicationTopology:
    application_id: str
    profile_id: str
    domains: tuple[CompiledDomain, ...]
    adapter_bindings: tuple[AdapterBinding, ...]
    transports: tuple[str, ...] = ()
    manifest_version: int = 1

    def domain(self, domain_id: str) -> CompiledDomain:
        return next(item for item in self.domains if item.definition.domain_id == domain_id)
