from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from backend_platform.authorization.decisions import AuthorizationTrace
from backend_platform.authorization.facts import ExecutionContext
from backend_platform.authorization.vocabulary import AuditCategory


@dataclass(frozen=True, slots=True)
class IdempotencyLookup:
    value: object | None = None
    found: bool = False


class IdempotencyKeyConflict(RuntimeError):
    """Another transaction completed the same operation request first."""


class ConcurrencyConflict(RuntimeError):
    """The authoritative resource revision no longer matches the request."""


@dataclass(frozen=True, slots=True)
class IdempotencyClaim:
    """Authorization boundary and canonical request meaning bound to one key."""

    authority_scope_id: str
    subject_id: str
    authority_fingerprint: str
    request_fingerprint: str


@dataclass(frozen=True, slots=True)
class ConcurrencyClaim:
    authority_scope_id: str
    coordinate_id: str
    posture: str
    key: object
    token: object | None


@dataclass(frozen=True, slots=True)
class AuditRecord:
    """The immutable authority provenance committed with one mutation."""

    event_key: str
    operation_id: str
    context: ExecutionContext
    authorization: AuthorizationTrace
    category: AuditCategory
    input_value: object
    value: object
    subject_domain: str
    target_entity_type: str | None = None
    target_entity_id: str | None = None
    metadata: tuple[tuple[str, str | int | float | bool | None], ...] = ()


class TransactionManager(Protocol):
    def run(self, action: Callable[[], object]) -> object: ...


class InvariantEnforcer(Protocol):
    def enforce(self, invariant_id: str, value: object) -> None: ...


class IdempotencyManager(Protocol):
    def run(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        action: Callable[[], object],
    ) -> object: ...

    def lookup(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        replay_contract: type[object],
    ) -> IdempotencyLookup: ...

    def record(
        self,
        operation_id: str,
        key: object,
        claim: IdempotencyClaim,
        value: object,
    ) -> None: ...


class ConcurrencyManager(Protocol):
    def run(
        self,
        claim: ConcurrencyClaim,
        action: Callable[[], object],
    ) -> object: ...


class ConcurrencyRevisionSource(Protocol):
    """Authority-owned revision truth used to initialize/backfill a sidecar."""

    def current_revision(
        self, authority_scope_id: str, coordinate_id: str, key: object
    ) -> int | None: ...

    def semantic_configuration(self) -> tuple[tuple[str, object], ...]: ...


class AuditSink(Protocol):
    def record(self, record: AuditRecord) -> None: ...


class OutboxSink(Protocol):
    def enqueue(self, event: str, value: object) -> None: ...


@dataclass(frozen=True, slots=True)
class OperationMeasurementRecord:
    operation_id: str
    measurement_key: str
    outcome: str
    duration_ms: float
    failure_class: str | None = None
    mutation: bool = False


class MeasurementSink(Protocol):
    def record(self, record: OperationMeasurementRecord) -> None: ...


@dataclass(frozen=True, slots=True)
class CompiledExecutionBindings:
    transaction: TransactionManager | None
    invariant_enforcer: InvariantEnforcer | None
    idempotency: IdempotencyManager | None
    concurrency: ConcurrencyManager | None
    audit: AuditSink | None
    outbox: OutboxSink | None
    measurement: MeasurementSink
