"""The write-safety phases of a mutation, in the order the platform declares.

Split from `executor` because the orchestration and the write-safety posture
answer different questions and were growing into one function. `executor` owns
"bind, validate, load facts, authorize, hand over"; this module owns everything
between opening a transaction and committing it.

A phase is appended to the trace when it runs, never because it was intended to.
The trace is the evidence for the phase order, so a phase named for work that
was skipped turns that evidence into fiction.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, is_dataclass
from hashlib import sha256
from typing import cast

from backend_platform.authorization import AuthorizationProof, ExecutionContext
from backend_platform.compiler.operations import CompiledOperation
from backend_platform.operations.definitions import ConcurrencyPosture, IdempotencyKeySource
from backend_platform.persistence.contracts import (
    AuditRecord,
    ConcurrencyClaim,
    ConcurrencyManager,
    IdempotencyClaim,
)


class MutationMechanismMissing(RuntimeError):
    """A compiled mutation reached a phase whose mechanism was never bound.

    The compiler refuses this combination, so reaching it means a compiled
    operation was assembled by something other than `compile_application`.
    """


@dataclass(frozen=True, slots=True)
class MutationExecution:
    """The authorized inputs carried together through the mutation boundary."""

    operation: CompiledOperation
    validated: object
    context: ExecutionContext
    proof: AuthorizationProof[object]
    invoke_handler: Callable[[], object]
    phases: list[str]


def execute_mutation(
    execution: MutationExecution,
) -> tuple[object, bool]:
    operation = execution.operation
    posture = operation.definition.write_safety
    transaction = operation.execution.transaction
    if posture is None or transaction is None:
        raise MutationMechanismMissing("compiled mutation is missing its write-safety mechanisms")

    if posture.idempotency is None:
        result = _run_transaction(execution, lambda: _transaction_body(execution, None))
        return result, False
    if operation.execution.idempotency is None:
        raise MutationMechanismMissing("compiled mutation is missing its idempotency mechanism")
    manager = operation.execution.idempotency
    replay_contract = posture.idempotency.replay_contract
    claim = _idempotency_claim(execution.validated, execution.context, execution.proof)
    key = (
        claim.request_fingerprint
        if posture.idempotency.key_source is IdempotencyKeySource.CANONICAL_INPUT
        else field_value(execution.validated, posture.idempotency.key_field)
    )
    operation_id = operation.definition.operation_id

    def guarded() -> tuple[object, bool]:
        execution.phases.append("acquire_idempotency")
        return cast(
            tuple[object, bool],
            manager.run(
                operation_id,
                key,
                claim,
                lambda: _execute_idempotent(
                    execution,
                    key,
                    claim,
                    replay_contract,
                ),
            ),
        )

    result, replayed = cast(tuple[object, bool], _run_transaction(execution, guarded))
    if not replayed:
        execution.phases.append("idempotency_recorded")
    return result, replayed


def _run_transaction(execution: MutationExecution, action: Callable[[], object]) -> object:
    transaction = execution.operation.execution.transaction
    if transaction is None:
        raise MutationMechanismMissing("compiled mutation is missing its transaction mechanism")
    execution.phases.append("begin_transaction")
    result = transaction.run(action)
    execution.phases.append("commit_transaction")
    return result


def _execute_idempotent(
    execution: MutationExecution,
    key: object,
    claim: IdempotencyClaim,
    replay_contract: type[object],
) -> tuple[object, bool]:
    operation = execution.operation
    manager = operation.execution.idempotency
    if manager is None:
        raise MutationMechanismMissing("compiled mutation is missing its idempotency mechanism")
    existing = manager.lookup(operation.definition.operation_id, key, claim, replay_contract)
    if existing.found:
        execution.phases.append("idempotency_replay")
        return existing.value, True
    result = _transaction_body(execution, (key, claim))
    return result, False


def _transaction_body(
    execution: MutationExecution,
    record_idempotency: tuple[object, object] | None,
) -> object:
    operation = execution.operation
    posture = operation.definition.write_safety
    assert posture is not None

    def execute_guarded() -> object:
        result = execution.invoke_handler()
        _enforce_invariants(operation, result, execution.phases)
        _record_effects(execution, result)
        if record_idempotency is not None:
            manager = operation.execution.idempotency
            if manager is None:
                raise MutationMechanismMissing(
                    "compiled mutation is missing its idempotency mechanism"
                )
            key, claim = record_idempotency
            assert isinstance(claim, IdempotencyClaim)
            execution.phases.append("record_idempotency")
            manager.record(operation.definition.operation_id, key, claim, result)
        return result

    if posture.concurrency is not ConcurrencyPosture.NONE:
        if operation.execution.concurrency is None:
            raise MutationMechanismMissing("compiled mutation is missing its concurrency mechanism")
        execution.phases.append("check_concurrency")
        token = field_value(execution.validated, posture.concurrency_token_field)
        key = field_value(execution.validated, posture.concurrency_key_field)
        claims = tuple(
            ConcurrencyClaim(
                execution.context.authority_scope_id,
                coordinate,
                posture.concurrency.value,
                key,
                token,
            )
            for coordinate in operation.concurrency_coordinates
        )
        return _run_concurrency_claims(
            operation.execution.concurrency,
            claims,
            execute_guarded,
        )
    return execute_guarded()


def _run_concurrency_claims(
    manager: ConcurrencyManager,
    claims: tuple[ConcurrencyClaim, ...],
    action: Callable[[], object],
) -> object:
    if not claims:
        return action()
    head, *tail = claims
    return manager.run(
        head,
        lambda: _run_concurrency_claims(manager, tuple(tail), action),
    )


def _enforce_invariants(
    operation: CompiledOperation,
    result: object,
    phases: list[str],
) -> None:
    posture = operation.definition.write_safety
    if posture is None or not posture.affected_invariants:
        return
    if operation.execution.invariant_enforcer is None:
        raise MutationMechanismMissing("compiled mutation is missing its invariant enforcer")
    phases.append("enforce_invariants")
    for invariant_id in posture.affected_invariants:
        operation.execution.invariant_enforcer.enforce(invariant_id, result)


def _record_effects(
    execution: MutationExecution,
    result: object,
) -> None:
    """Audit, then outbox, both inside the transaction that produced the write.

    Recording either after the commit would leave a durable mutation whose
    evidence can be lost independently of it.
    """

    operation = execution.operation
    execution.phases.append("record_audit")
    if operation.execution.audit is None or operation.definition.audit_event is None:
        raise MutationMechanismMissing("compiled mutation is missing its audit mechanism")
    target = operation.definition.audit_target
    target_value = (
        result if target is not None and target.source == "output" else execution.validated
    )
    operation.execution.audit.record(
        AuditRecord(
            event_key=operation.definition.audit_event,
            operation_id=operation.definition.operation_id,
            context=execution.context,
            authorization=execution.proof.decision.trace,
            category=operation.authorization.definition.audit_category,
            input_value=execution.validated,
            value=result,
            subject_domain=operation.definition.owner_domain.split(".", 1)[0],
            target_entity_type=target.entity_type if target is not None else None,
            target_entity_id=(
                ":".join(
                    str(field_value(target_value, field)) for field in target.identifier_fields
                )
                if target is not None
                else None
            ),
            metadata=tuple(
                (
                    item.key,
                    _audit_metadata_value(execution.validated, result, item.source, item.field),
                )
                for item in (target.metadata if target is not None else ())
            ),
        )
    )
    if not operation.definition.outbox_events:
        return
    execution.phases.append("enqueue_outbox")
    if operation.execution.outbox is None:
        raise MutationMechanismMissing("compiled mutation is missing its outbox mechanism")
    for event in operation.definition.outbox_events:
        operation.execution.outbox.enqueue(event, result)


def _audit_metadata_value(
    input_value: object, output_value: object, source: str, field: str
) -> str | int | float | bool | None:
    value = field_value(output_value if source == "output" else input_value, field)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def field_value(value: object, field: str | None) -> object | None:
    if field is None:
        return None
    current: object = value
    for member in field.split("."):
        if isinstance(current, Mapping):
            current = cast(Mapping[object, object], current).get(member)
        else:
            current = cast(object, getattr(current, member))
    return current


def _idempotency_claim(
    value: object,
    context: ExecutionContext,
    proof: AuthorizationProof[object],
) -> IdempotencyClaim:
    dump = getattr(value, "model_dump", None)
    if callable(dump):
        plain = dump(mode="json")
    elif is_dataclass(value) and not isinstance(value, type):
        plain = asdict(value)
    else:
        plain = value
    try:
        encoded = json.dumps(plain, sort_keys=True, separators=(",", ":")).encode()
    except (TypeError, ValueError) as error:
        raise TypeError("idempotent mutation inputs must be canonical JSON values") from error
    return IdempotencyClaim(
        authority_scope_id=context.authority_scope_id,
        subject_id=context.effective_subject_id,
        authority_fingerprint=_authority_fingerprint(context, proof),
        request_fingerprint=sha256(encoded).hexdigest(),
    )


def _authority_fingerprint(
    context: ExecutionContext,
    proof: AuthorizationProof[object],
) -> str:
    """Bind replay to the exact authority that could influence the handler.

    A handler receives the authorization proof and can inspect its complete
    decision, so principal, actor, acting mode, delegation, impersonation,
    grants, override evidence, and visibility scope are request meaning—not
    incidental metadata. Replaying across any of them would return a result and
    audit attributed to a different authority context.
    """

    encoded = json.dumps(
        {
            "context": {
                "principal_id": context.principal_id,
                "actor_id": context.actor_id,
                "effective_subject_id": context.effective_subject_id,
                "authority_scope_id": context.authority_scope_id,
                "acting_mode": context.acting_mode.value,
                "impersonation_session_id": context.impersonation_session_id,
            },
            "decision": asdict(proof.decision),
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return sha256(encoded).hexdigest()


__all__ = ["MutationExecution", "MutationMechanismMissing", "execute_mutation", "field_value"]
