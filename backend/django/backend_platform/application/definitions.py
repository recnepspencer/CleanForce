from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from backend_platform.application.semantics import ProviderSemanticIdentity
from backend_platform.operations.definitions import (
    MutationOperationDefinition,
    OperationDefinition,
    QueryOperationDefinition,
)
from backend_platform.persistence.invariants import (
    ConstraintTarget,
    DurableEnforcement,
)
from backend_platform.vocabulary.compiled_identities import DomainIdentity, OperationIdentity

if TYPE_CHECKING:
    from backend_platform.authorization import AuthorizationPlanDefinition


class CapabilityKind(StrEnum):
    READ = "read"
    COMMAND = "command"


class FeatureScope(StrEnum):
    DEPLOYMENT = "deployment"
    RUNTIME = "runtime"
    AUTHORITY_SCOPE = "authority_scope"
    USER = "user"


class ProjectionConsequence(StrEnum):
    PERSISTED = "persisted"
    CACHED = "cached"
    SEARCH = "search"
    PUBLISHED = "published"


class ApplicationInvariantMechanism(StrEnum):
    """Race-prevention mechanism for an invariant PostgreSQL cannot express."""

    OPTIMISTIC = "optimistic"
    SERIALIZED = "serialized"


class AdapterGuarantee(StrEnum):
    """Behavior a deployment binding explicitly claims and must prove.

    Guarantees belong to the binding rather than the provider class: the same
    implementation may be configured against an ephemeral test substrate or a
    durable production substrate. The proof manifest therefore follows the
    deployed claim instead of guessing from a class name.
    """

    DURABLE_TRANSACTION = "durable_transaction"


@dataclass(frozen=True, slots=True)
class ApplicationInvariantProof:
    mechanism: ApplicationInvariantMechanism
    operation_ids: tuple[str, ...]
    coordinate_key_field: str
    rationale: str
    coordinate_contract: object


@dataclass(frozen=True, slots=True)
class AuthoritySemanticContract:
    """The durable meaning a production authority promises to preserve."""

    authority_id: str
    representation: str
    constraints: tuple[str, ...]
    indexes: tuple[str, ...]
    relationships: tuple[str, ...]
    revisions: tuple[str, ...]
    scopes: tuple[str, ...]
    postconditions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AuthorityDefinition:
    authority_id: str
    owner_domain: str
    semantic_contract: AuthoritySemanticContract | None = None


@dataclass(frozen=True, slots=True)
class CapabilityDefinition:
    capability_id: str
    owner_domain: str
    contract: type[object]
    kind: CapabilityKind
    dependencies: tuple[str, ...] = ()
    # Deliberately carries no scope or policy vocabulary. This is a *port*
    # capability — the unit of cross-domain import, matched by `contract` in
    # `compile_dependencies`. The access capability an authorization plan names
    # is a different idea that happens to share the word, and it is declared on
    # the plan itself.


@dataclass(frozen=True, slots=True)
class ProjectionDefinition:
    projection_id: str
    owner_domain: str
    sources: tuple[str, ...]
    consequence: ProjectionConsequence
    consistency: str
    rebuildable: bool
    compatibility_id: str


@dataclass(frozen=True, slots=True)
class DurableInvariantDefinition:
    invariant_id: str
    owner_domain: str
    authority_id: str
    enforcement: DurableEnforcement
    constraint: ConstraintTarget | None = None
    application_proof: ApplicationInvariantProof | None = None
    """The PostgreSQL object enforcing this, when the invariant is expressible.

    `None` means no `UNIQUE`, `NOT NULL`, `CHECK`, foreign-key or exclusion
    constraint states it, which is the only honest reason to enforce a durable
    invariant in application code. Declaring a constraint here and then choosing
    `APPLICATION` is refused by the compiler: two transactions that both read a
    clean world and both write is not something a check in Python can lose to
    only occasionally.
    """

    def __post_init__(self) -> None:
        if self.enforcement is DurableEnforcement.DATABASE and self.constraint is None:
            raise ValueError(
                f"durable invariant {self.invariant_id!r} claims database enforcement "
                "without naming the constraint that enforces it"
            )
        if self.enforcement is DurableEnforcement.APPLICATION and self.application_proof is None:
            raise ValueError(
                f"durable invariant {self.invariant_id!r} claims application enforcement "
                "without naming its race-prevention proof"
            )


@dataclass(frozen=True, slots=True)
class FeatureDefinition:
    feature_id: str
    owner_domain: str
    scope: FeatureScope
    default_enabled: bool
    dependencies: tuple[str, ...] = ()
    mutually_exclusive_with: tuple[str, ...] = ()
    removal_gate: str | None = None


@dataclass(frozen=True, slots=True)
class FeatureDecision:
    feature_id: str
    enabled: bool


@dataclass(frozen=True, slots=True)
class AdapterBinding:
    contract: type[object]
    provider: object
    owner_domain: str
    writes_authorities: tuple[str, ...] = ()
    proves_invariants: tuple[str, ...] = ()
    requires: tuple[type[object], ...] = ()
    guarantees: tuple[AdapterGuarantee, ...] = ()
    provider_identity: ProviderSemanticIdentity | None = None


@dataclass(frozen=True, slots=True)
class DomainDefinition:
    domain_id: str = ""
    authorities: tuple[AuthorityDefinition, ...] = ()
    capabilities: tuple[CapabilityDefinition, ...] = ()
    operations: tuple[OperationDefinition, ...] = ()
    projections: tuple[ProjectionDefinition, ...] = ()
    invariants: tuple[DurableInvariantDefinition, ...] = ()
    features: tuple[FeatureDefinition, ...] = ()
    authorization_plans: tuple[AuthorizationPlanDefinition, ...] = ()
    imports: tuple[str, ...] = ()
    identity: DomainIdentity | None = None

    def __post_init__(self) -> None:
        operation_ids = tuple(str(item.operation_id) for item in self.operations)
        if len(operation_ids) != len(set(operation_ids)):
            raise ValueError("a domain must admit each operation identity exactly once")
        if self.identity is not None:
            if DomainIdentity(str(self.identity)) is not self.identity:
                raise TypeError("domain identity must be the canonical DomainIdentity value")
            if self.domain_id:
                raise TypeError("author a domain with identity, not identity plus domain_id")
            object.__setattr__(self, "domain_id", str(self.identity))
        elif not self.domain_id:
            raise TypeError("a domain requires domain_id or a DomainIdentity")
        plans = {id(item) for item in self.authorization_plans}
        authorities = {id(item) for item in self.authorities}
        invariants = {id(item) for item in self.invariants}
        for operation in self.operations:
            if not isinstance(
                operation,
                (QueryOperationDefinition, MutationOperationDefinition),
            ):
                if self.identity is not None:
                    raise TypeError(
                        "typed domains accept only QueryOperationDefinition or "
                        "MutationOperationDefinition"
                    )
                continue
            operation_identity = operation.operation_id
            if not isinstance(operation_identity, OperationIdentity):
                raise TypeError(
                    "typed operation definitions require canonical OperationIdentity values"
                )
            if self.identity is None or operation_identity.domain is not self.identity:
                raise ValueError(
                    f"operation {operation.operation_id!r} must reuse its domain's exact identity"
                )
            if id(operation.authorization_definition) not in plans:
                raise ValueError(
                    f"operation {operation.operation_id!r} must reference the exact "
                    "authorization plan admitted by its domain"
                )
            if any(
                id(authority) not in authorities
                for authority in operation.written_authority_definitions
            ):
                raise ValueError(
                    f"operation {operation.operation_id!r} writes an authority object "
                    "not admitted by its domain"
                )
            # Reads may cross domains, so only same-domain read objects can be
            # admission-checked here; foreign reads are resolved against the
            # whole topology by the application compiler.
            if any(
                id(authority) not in authorities
                for authority in operation.read_authority_definitions
                if authority.owner_domain == self.domain_id
            ):
                raise ValueError(
                    f"operation {operation.operation_id!r} reads an authority object "
                    "not admitted by its domain"
                )
            if any(
                id(invariant) not in invariants for invariant in operation.invariant_definitions
            ):
                raise ValueError(
                    f"operation {operation.operation_id!r} references an invariant "
                    "object not admitted by its domain"
                )


@dataclass(frozen=True, slots=True)
class DeploymentProfile:
    profile_id: str
    domain_ids: tuple[str, ...]
    adapter_bindings: tuple[AdapterBinding, ...] = ()
    feature_decisions: tuple[FeatureDecision, ...] = ()
    transports: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ApplicationDefinition:
    application_id: str
    domains: tuple[DomainDefinition, ...]
    deployment: DeploymentProfile
