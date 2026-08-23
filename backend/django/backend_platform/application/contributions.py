from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from backend_platform.application.definitions import (
    AdapterBinding,
    AdapterGuarantee,
    AuthorityDefinition,
    DomainDefinition,
    DurableInvariantDefinition,
)
from backend_platform.application.provider_contracts import (
    provider_contract_data_members,
    provider_contract_violations,
)
from backend_platform.application.semantics import (
    ProviderDeclaration,
    ProviderSemanticIdentity,
    provider_semantic_identity,
)
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.persistence import ConcurrencyRevisionSource
from backend_platform.source_coordinates import SourceCoordinate, capture_source_coordinate

if TYPE_CHECKING:
    from backend_platform.http.definitions import DomainHttpDefinition


ProviderFactory = Callable[[], object]


@dataclass(frozen=True, slots=True, eq=False)
class ProviderDefinition:
    implementation: type[object]
    satisfies: tuple[type[object], ...]
    writes: tuple[AuthorityDefinition, ...] = ()
    proves: tuple[DurableInvariantDefinition, ...] = ()
    guarantees: tuple[AdapterGuarantee, ...] = ()
    factory: ProviderFactory | None = field(default=None, compare=False, repr=False)
    source: SourceCoordinate | None = field(
        default_factory=capture_source_coordinate,
        compare=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if not isinstance(_runtime_value(self.implementation), type):
            raise TypeError("provider implementation must be a concrete type")
        if not self.satisfies:
            raise ValueError("a provider must satisfy at least one typed contract")
        if len(set(self.satisfies)) != len(self.satisfies):
            raise ValueError("a provider cannot repeat a satisfied contract")
        if any(not isinstance(_runtime_value(item), type) for item in self.satisfies):
            raise TypeError("provider contracts must be types")
        for contract in self.satisfies:
            data_members = provider_contract_data_members(contract)
            if data_members:
                raise TypeError(
                    f"provider contract {contract.__qualname__} has unsupported data "
                    f"members {data_members!r}; expose behavior through typed methods"
                )
            violations = provider_contract_violations(self.implementation, contract)
            if violations:
                raise TypeError(
                    f"provider {self.implementation.__qualname__} does not satisfy "
                    f"{contract.__qualname__}: incompatible methods {violations!r}"
                )

    def construct(self, override: object | None = None) -> object:
        provider = override
        if provider is None:
            provider = self.factory() if self.factory is not None else self.implementation()
        if not isinstance(provider, self.implementation):
            raise TypeError(
                f"provider override must be {self.implementation.__qualname__}, "
                f"got {type(provider).__qualname__}"
            )
        for contract in self.satisfies:
            violations = provider_contract_violations(provider, contract)
            if violations:
                raise TypeError(
                    f"provider instance {type(provider).__qualname__} does not satisfy "
                    f"{contract.__qualname__}: incompatible methods {violations!r}"
                )
        return provider


@dataclass(frozen=True, slots=True)
class AdapterSetDefinition:
    domain: DomainDefinition
    providers: tuple[ProviderDefinition, ...]

    def __post_init__(self) -> None:
        admitted_authorities = {id(item) for item in self.domain.authorities}
        admitted_invariants = {id(item) for item in self.domain.invariants}
        contracts: set[type[object]] = set()
        for provider in self.providers:
            if contracts.intersection(provider.satisfies):
                raise ValueError("an adapter contract must have exactly one provider")
            contracts.update(provider.satisfies)
            if any(id(item) not in admitted_authorities for item in provider.writes):
                raise ValueError("provider writes must reference exact domain authorities")
            if any(id(item) not in admitted_invariants for item in provider.proves):
                raise ValueError("provider proofs must reference exact domain invariants")


@dataclass(frozen=True, slots=True)
class PlatformAdapterSetDefinition:
    providers: tuple[ProviderDefinition, ...]

    def __post_init__(self) -> None:
        for provider in self.providers:
            if provider.writes or provider.proves:
                raise ValueError(
                    "shared platform mechanisms cannot claim domain writes or invariants"
                )


AdapterSet = AdapterSetDefinition | PlatformAdapterSetDefinition


@dataclass(frozen=True, slots=True)
class NativeDomainContribution:
    domain: DomainDefinition
    http: DomainHttpDefinition
    adapters: AdapterSetDefinition
    concurrency_revision_sources: tuple[type[ConcurrencyRevisionSource], ...] = ()

    def __post_init__(self) -> None:
        if self.http.domain is not self.domain:
            raise ValueError("HTTP contribution must reuse the exact domain definition")
        if self.adapters.domain is not self.domain:
            raise ValueError("adapter contribution must reuse the exact domain definition")


@dataclass(frozen=True, slots=True)
class BoundAdapterSet:
    providers: tuple[tuple[ProviderDefinition, object], ...]
    bindings: tuple[AdapterBinding, ...]

    def provider(self, implementation: type[object]) -> object:
        matches = tuple(
            provider
            for definition, provider in self.providers
            if definition.implementation is implementation
        )
        if len(matches) != 1:
            raise LookupError(
                f"expected one provider for {implementation.__qualname__}, found {len(matches)}"
            )
        return matches[0]


def declared_adapter_bindings(
    adapter_sets: tuple[AdapterSet, ...],
    identities: Mapping[str, ProviderSemanticIdentity],
) -> tuple[AdapterBinding, ...]:
    _validate_adapter_sets(adapter_sets)
    return tuple(
        binding
        for adapter_set in adapter_sets
        for provider in adapter_set.providers
        for binding in _bindings(
            adapter_set.domain if isinstance(adapter_set, AdapterSetDefinition) else None,
            provider,
            ProviderDeclaration(_implementation_id(provider.implementation)),
            identities,
        )
    )


def bind_adapter_sets(
    adapter_sets: tuple[AdapterSet, ...],
    identities: Mapping[str, ProviderSemanticIdentity],
    overrides: Mapping[ProviderDefinition, object] | None = None,
) -> BoundAdapterSet:
    _validate_adapter_sets(adapter_sets)
    configured = overrides or {}
    providers: list[tuple[ProviderDefinition, object]] = []
    bindings: list[AdapterBinding] = []
    for adapter_set in adapter_sets:
        for definition in adapter_set.providers:
            provider = definition.construct(_override_for(definition, configured))
            providers.append((definition, provider))
            bindings.extend(
                _bindings(
                    adapter_set.domain if isinstance(adapter_set, AdapterSetDefinition) else None,
                    definition,
                    provider,
                    identities,
                )
            )
    return BoundAdapterSet(tuple(providers), tuple(bindings))


def runtime_provider_identities(
    adapter_sets: tuple[AdapterSet, ...],
) -> dict[str, ProviderSemanticIdentity]:
    _validate_adapter_sets(adapter_sets)
    result: dict[str, ProviderSemanticIdentity] = {}
    for adapter_set in adapter_sets:
        for definition in adapter_set.providers:
            identity = provider_semantic_identity(definition.construct())
            repeated = provider_semantic_identity(definition.construct())
            if repeated != identity:
                raise ValueError(
                    f"provider factory for {definition.implementation.__qualname__} "
                    "has nondeterministic semantic identity"
                )
            for contract in definition.satisfies:
                contract_id = _contract_id(contract)
                if contract_id in result:
                    raise ValueError(f"duplicate adapter contract {contract_id!r}")
                result[contract_id] = identity
    return result


def provider_identity_diagnostics(
    adapter_sets: tuple[AdapterSet, ...],
    identities: Mapping[str, ProviderSemanticIdentity],
    *,
    artifact_source: SourceCoordinate | None = None,
    correction: str = "run manage.py generate_compiled_api_artifacts <module:factory>",
) -> tuple[CompilationDiagnostic, ...]:
    """Report recorded-provider drift at the declaration that needs repair.

    Provider identities are generated from the same adapter definitions that
    compile the application.  Keeping this reconciliation beside those
    definitions lets every deployment facade produce the same actionable
    diagnostic without inventing a second provider inventory.
    """

    _validate_adapter_sets(adapter_sets)
    sources: dict[str, SourceCoordinate | None] = {}
    expected: set[str] = set()
    for adapter_set in adapter_sets:
        for provider in adapter_set.providers:
            for contract in provider.satisfies:
                contract_id = _contract_id(contract)
                expected.add(contract_id)
                sources[contract_id] = provider.source

    diagnostics: list[CompilationDiagnostic] = []
    for contract_id in sorted(expected - set(identities)):
        diagnostics.append(
            CompilationDiagnostic(
                code="provider.identity_missing",
                location=contract_id,
                message="recorded provider identity is missing from the generated authority",
                source=sources.get(contract_id) or artifact_source,
                correction=correction,
            )
        )
    for contract_id in sorted(set(identities) - expected):
        diagnostics.append(
            CompilationDiagnostic(
                code="provider.identity_extra",
                location=contract_id,
                message="generated provider identity has no current provider contract",
                source=artifact_source,
                correction=correction,
            )
        )
    return tuple(diagnostics)


def _bindings(
    domain: DomainDefinition | None,
    definition: ProviderDefinition,
    provider: object,
    identities: Mapping[str, ProviderSemanticIdentity],
) -> tuple[AdapterBinding, ...]:
    return tuple(
        AdapterBinding(
            contract=contract,
            provider=provider,
            owner_domain=str(domain.domain_id) if domain is not None else "platform",
            writes_authorities=tuple(item.authority_id for item in definition.writes),
            proves_invariants=tuple(item.invariant_id for item in definition.proves),
            guarantees=definition.guarantees,
            provider_identity=identities[_contract_id(contract)],
        )
        for contract in definition.satisfies
    )


def _contract_id(contract: type[object]) -> str:
    return f"{contract.__module__}.{contract.__qualname__}"


def _implementation_id(implementation: type[object]) -> str:
    return f"{implementation.__module__}.{implementation.__qualname__}"


def _runtime_value(value: object) -> object:
    """Keep hostile runtime admission checks visible to strict static analysis."""

    return value


def _validate_adapter_sets(adapter_sets: tuple[AdapterSet, ...]) -> None:
    contracts: set[type[object]] = set()
    implementations: set[type[object]] = set()
    for adapter_set in adapter_sets:
        for definition in adapter_set.providers:
            overlap = contracts.intersection(definition.satisfies)
            if overlap:
                names = tuple(sorted(item.__qualname__ for item in overlap))
                raise ValueError(f"adapter contracts are contributed twice: {names!r}")
            contracts.update(definition.satisfies)
            if definition.implementation in implementations:
                raise ValueError(
                    f"provider implementation {definition.implementation.__qualname__} "
                    "is configured more than once"
                )
            implementations.add(definition.implementation)


def _override_for(
    definition: ProviderDefinition,
    overrides: Mapping[ProviderDefinition, object],
) -> object | None:
    matches = tuple(value for candidate, value in overrides.items() if candidate is definition)
    if len(matches) > 1:
        raise ValueError("a provider definition cannot have multiple overrides")
    return matches[0] if matches else None


__all__ = [
    "AdapterSetDefinition",
    "BoundAdapterSet",
    "NativeDomainContribution",
    "PlatformAdapterSetDefinition",
    "ProviderDefinition",
    "bind_adapter_sets",
    "declared_adapter_bindings",
    "provider_identity_diagnostics",
    "runtime_provider_identities",
]
