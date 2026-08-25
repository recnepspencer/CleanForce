from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

from backend_platform.source_coordinates import SourceCoordinate, capture_source_coordinate
from backend_platform.vocabulary.compiled_identities import (
    OperationIdentity,
    ProblemIdentity,
)


class OperationKind(StrEnum):
    QUERY = "query"
    MUTATION = "mutation"


class CollectionScope(StrEnum):
    SINGLE = "single"
    COLLECTION = "collection"


class TransactionPosture(StrEnum):
    NONE = "none"
    REQUIRED = "required"


class RetryPosture(StrEnum):
    NEVER = "never"
    SAFE = "safe"
    NATURALLY_IDEMPOTENT = "naturally_idempotent"


class ConcurrencyPosture(StrEnum):
    NONE = "none"
    OPTIMISTIC = "optimistic"
    SERIALIZED = "serialized"


class IdempotencyKeySource(StrEnum):
    FIELD = "field"
    CANONICAL_INPUT = "canonical_input"


@dataclass(frozen=True, slots=True)
class IdempotencyPosture:
    key_contract: type[object]
    replay_contract: type[object]
    key_field: str | None
    key_source: IdempotencyKeySource = IdempotencyKeySource.FIELD


@dataclass(frozen=True, slots=True)
class WriteSafetyPosture:
    transaction: TransactionPosture
    retry: RetryPosture
    concurrency: ConcurrencyPosture
    affected_invariants: tuple[str, ...]
    idempotency: IdempotencyPosture | None = None
    concurrency_token_field: str | None = None
    concurrency_key_field: str | None = None


@dataclass(frozen=True, slots=True)
class ProblemDefinition:
    identity: ProblemIdentity | str
    status: int
    payload: type[object]
    code: str | None = None
    source: SourceCoordinate | None = field(
        default_factory=capture_source_coordinate,
        compare=False,
        repr=False,
    )

    def __post_init__(self) -> None:
        if isinstance(self.identity, ProblemIdentity):
            try:
                canonical = self.identity.domain.problem(self.identity.suffix)
            except ValueError as error:
                raise TypeError(
                    "problem identity must be the canonical value returned by "
                    "DomainIdentity.problem()"
                ) from error
            if self.identity is not canonical:
                raise TypeError(
                    "problem identity must be the canonical value returned by "
                    "DomainIdentity.problem()"
                )

    @property
    def problem_id(self) -> str:
        return str(self.identity)

    @property
    def contract(self) -> type[object]:
        return self.payload


class OperationProblem(Exception):
    def __init__(self, problem: ProblemDefinition | str, payload: object) -> None:
        self.definition = problem if isinstance(problem, ProblemDefinition) else None
        self.problem_id = problem.problem_id if isinstance(problem, ProblemDefinition) else problem
        self.payload = payload
        if isinstance(problem, ProblemDefinition) and problem.code is not None:
            actual_code = getattr(payload, "code", None)
            if actual_code != problem.code:
                raise ValueError(
                    f"problem {problem.problem_id!r} requires code {problem.code!r}, "
                    f"got {actual_code!r}"
                )
        super().__init__(self.problem_id)


@dataclass(frozen=True, slots=True)
class AuditMetadataDefinition:
    key: str
    field: str
    source: str = "input"


@dataclass(frozen=True, slots=True)
class AuditTargetDefinition:
    entity_type: str
    identifier_fields: tuple[str, ...]
    source: str = "input"
    metadata: tuple[AuditMetadataDefinition, ...] = ()


@dataclass(frozen=True, slots=True)
class AuditDefinition:
    event: str
    target: AuditTargetDefinition


class AuthorizationDefinitionReference(Protocol):
    @property
    def policy_id(self) -> str: ...

    @property
    def owner_domain(self) -> str: ...


class AuthorityDefinitionReference(Protocol):
    @property
    def authority_id(self) -> str: ...

    @property
    def owner_domain(self) -> str: ...


class InvariantDefinitionReference(Protocol):
    @property
    def invariant_id(self) -> str: ...

    @property
    def owner_domain(self) -> str: ...


@dataclass(frozen=True, slots=True)
class QueryPosture:
    """The read half of the authority ledger.

    A query names the authorities whose state it renders, exactly as a
    mutation names the authorities it writes. Reads may cross domains —
    rendering another domain's records is legal — so ownership is not
    validated here; the application compiler proves every read resolves to
    an authority some domain actually admits.
    """

    reads: tuple[AuthorityDefinitionReference, ...]


@dataclass(frozen=True, slots=True)
class MutationPosture:
    writes: tuple[AuthorityDefinitionReference, ...]
    audit: AuditDefinition
    invariants: tuple[InvariantDefinitionReference, ...] = ()
    retry: RetryPosture = RetryPosture.NEVER
    transaction: TransactionPosture = TransactionPosture.REQUIRED
    concurrency: ConcurrencyPosture = ConcurrencyPosture.NONE
    idempotency: IdempotencyPosture | None = None
    concurrency_token_field: str | None = None
    concurrency_key_field: str | None = None
    outbox_events: tuple[str, ...] = ()
    measurements: tuple[str, ...] = ()
    measurement_key: str | None = None

    def write_safety(self) -> WriteSafetyPosture:
        return WriteSafetyPosture(
            transaction=self.transaction,
            retry=self.retry,
            concurrency=self.concurrency,
            affected_invariants=tuple(item.invariant_id for item in self.invariants),
            idempotency=self.idempotency,
            concurrency_token_field=self.concurrency_token_field,
            concurrency_key_field=self.concurrency_key_field,
        )


@dataclass(frozen=True, slots=True)
class OperationDefinition:
    operation_id: str
    owner_domain: str
    kind: OperationKind
    input_contract: type[object]
    output_contract: type[object]
    handler: Callable[..., object]
    authorization_id: str
    collection_scope: CollectionScope
    problems: tuple[ProblemDefinition, ...]
    audit_event: str | None
    write_safety: WriteSafetyPosture | None = None
    outbox_events: tuple[str, ...] = ()
    measurements: tuple[str, ...] = ()
    audit_target: AuditTargetDefinition | None = None
    measurement_key: str | None = None
    written_authorities: tuple[str, ...] = ()
    read_authorities: tuple[str, ...] = ()
    source: SourceCoordinate | None = field(
        default_factory=capture_source_coordinate,
        compare=False,
        repr=False,
    )
    authorization_definition: AuthorizationDefinitionReference | None = field(
        default=None,
        compare=False,
        repr=False,
    )
    written_authority_definitions: tuple[AuthorityDefinitionReference, ...] = field(
        default=(),
        compare=False,
        repr=False,
    )
    read_authority_definitions: tuple[AuthorityDefinitionReference, ...] = field(
        default=(),
        compare=False,
        repr=False,
    )
    invariant_definitions: tuple[InvariantDefinitionReference, ...] = field(
        default=(),
        compare=False,
        repr=False,
    )


class QueryOperationDefinition(OperationDefinition):
    __slots__ = ()

    def __init__(
        self,
        *,
        identity: OperationIdentity,
        input: type[object],
        output: type[object],
        handler: Callable[..., object],
        authorization: AuthorizationDefinitionReference,
        query: QueryPosture | None = None,
        collection: CollectionScope = CollectionScope.SINGLE,
        problems: tuple[ProblemDefinition, ...] = (),
    ) -> None:
        _validate_operation_references(identity, authorization, problems)
        reads = query.reads if query is not None else ()
        super().__init__(
            operation_id=identity,
            owner_domain=identity.domain,
            kind=OperationKind.QUERY,
            input_contract=input,
            output_contract=output,
            handler=handler,
            authorization_id=authorization.policy_id,
            collection_scope=collection,
            problems=problems,
            audit_event=None,
            read_authorities=tuple(item.authority_id for item in reads),
            authorization_definition=authorization,
            read_authority_definitions=reads,
        )


class MutationOperationDefinition(OperationDefinition):
    __slots__ = ()

    def __init__(
        self,
        *,
        identity: OperationIdentity,
        input: type[object],
        output: type[object],
        handler: Callable[..., object],
        authorization: AuthorizationDefinitionReference,
        mutation: MutationPosture,
        problems: tuple[ProblemDefinition, ...] = (),
        collection: CollectionScope = CollectionScope.SINGLE,
    ) -> None:
        _validate_operation_references(identity, authorization, problems)
        _validate_mutation_references(identity, mutation)
        super().__init__(
            operation_id=identity,
            owner_domain=identity.domain,
            kind=OperationKind.MUTATION,
            input_contract=input,
            output_contract=output,
            handler=handler,
            authorization_id=authorization.policy_id,
            collection_scope=collection,
            problems=problems,
            audit_event=mutation.audit.event,
            write_safety=mutation.write_safety(),
            outbox_events=mutation.outbox_events,
            measurements=mutation.measurements,
            audit_target=mutation.audit.target,
            measurement_key=mutation.measurement_key,
            written_authorities=tuple(item.authority_id for item in mutation.writes),
            authorization_definition=authorization,
            written_authority_definitions=mutation.writes,
            invariant_definitions=mutation.invariants,
        )


def _validate_operation_references(
    identity: OperationIdentity,
    authorization: AuthorizationDefinitionReference,
    problems: tuple[ProblemDefinition, ...],
) -> None:
    if not isinstance(identity, OperationIdentity):
        raise TypeError("operation identity must come from DomainIdentity.operation()")
    try:
        canonical_identity = identity.domain.operation(identity.suffix)
    except ValueError as error:
        raise TypeError(
            "operation identity must be the canonical value returned by DomainIdentity.operation()"
        ) from error
    if canonical_identity is not identity:
        raise TypeError(
            "operation identity must be the canonical value returned by DomainIdentity.operation()"
        )
    owner = str(identity.domain)
    if authorization.owner_domain != owner:
        raise ValueError(
            f"operation {identity!s} cannot use policy owned by {authorization.owner_domain!r}"
        )
    for problem in problems:
        if not isinstance(problem.identity, ProblemIdentity):
            raise TypeError(f"operation {identity!s} problems must use typed problem identities")
        try:
            canonical_problem = problem.identity.domain.problem(problem.identity.suffix)
        except ValueError as error:
            raise TypeError(
                f"operation {identity!s} problem identity must reuse the canonical "
                "DomainIdentity.problem() value"
            ) from error
        if canonical_problem is not problem.identity:
            raise TypeError(
                f"operation {identity!s} problem identity must reuse the canonical "
                "DomainIdentity.problem() value"
            )
        if problem.code is None:
            raise TypeError(
                f"operation {identity!s} problem {problem.problem_id!r} "
                "must declare its stable wire code"
            )
        if str(problem.identity.domain) != owner:
            raise ValueError(
                f"operation {identity!s} cannot publish problem {problem.problem_id!r}"
            )


def _validate_mutation_references(
    identity: OperationIdentity,
    mutation: MutationPosture,
) -> None:
    owner = str(identity.domain)
    if not mutation.writes:
        raise ValueError(f"mutation {identity!s} must declare written authorities")
    for authority in mutation.writes:
        if authority.owner_domain != owner:
            raise ValueError(
                f"mutation {identity!s} cannot write authority {authority.authority_id!r}"
            )
    for invariant in mutation.invariants:
        if invariant.owner_domain != owner:
            raise ValueError(
                f"mutation {identity!s} cannot claim invariant {invariant.invariant_id!r}"
            )
