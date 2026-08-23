from __future__ import annotations

from typing import cast

from backend_platform.application.definitions import AdapterBinding
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations.definitions import (
    ConcurrencyPosture,
    OperationDefinition,
    OperationKind,
)
from backend_platform.persistence.contracts import (
    AuditSink,
    CompiledExecutionBindings,
    ConcurrencyManager,
    IdempotencyManager,
    InvariantEnforcer,
    MeasurementSink,
    OutboxSink,
    TransactionManager,
)


def compile_execution_bindings(
    operation: OperationDefinition,
    bindings: tuple[AdapterBinding, ...],
) -> tuple[CompiledExecutionBindings | None, tuple[CompilationDiagnostic, ...]]:
    diagnostics: list[CompilationDiagnostic] = []
    measurement = cast(
        MeasurementSink | None,
        _binding(operation.operation_id, MeasurementSink, bindings, diagnostics),
    )
    transaction: TransactionManager | None = None
    invariant: InvariantEnforcer | None = None
    idempotency: IdempotencyManager | None = None
    concurrency: ConcurrencyManager | None = None
    audit: AuditSink | None = None
    outbox: OutboxSink | None = None
    if operation.kind is OperationKind.MUTATION:
        transaction = cast(
            TransactionManager | None,
            _binding(operation.operation_id, TransactionManager, bindings, diagnostics),
        )
        audit = cast(
            AuditSink | None,
            _binding(operation.operation_id, AuditSink, bindings, diagnostics),
        )
        posture = operation.write_safety
        if posture and posture.affected_invariants:
            invariant = cast(
                InvariantEnforcer | None,
                _binding(operation.operation_id, InvariantEnforcer, bindings, diagnostics),
            )
        if posture and posture.idempotency:
            idempotency = cast(
                IdempotencyManager | None,
                _binding(operation.operation_id, IdempotencyManager, bindings, diagnostics),
            )
        if posture and posture.concurrency is not ConcurrencyPosture.NONE:
            concurrency = cast(
                ConcurrencyManager | None,
                _binding(operation.operation_id, ConcurrencyManager, bindings, diagnostics),
            )
        if operation.outbox_events:
            outbox = cast(
                OutboxSink | None,
                _binding(operation.operation_id, OutboxSink, bindings, diagnostics),
            )
    if diagnostics:
        return None, tuple(diagnostics)
    assert measurement is not None
    return (
        CompiledExecutionBindings(
            transaction,
            invariant,
            idempotency,
            concurrency,
            audit,
            outbox,
            measurement,
        ),
        (),
    )


def _binding(
    operation_id: str,
    contract: type[object],
    bindings: tuple[AdapterBinding, ...],
    diagnostics: list[CompilationDiagnostic],
) -> object | None:
    matches = tuple(item.provider for item in bindings if item.contract is contract)
    if len(matches) != 1:
        contract_name = getattr(contract, "__name__", repr(contract))
        diagnostics.append(
            CompilationDiagnostic(
                "execution.binding_missing" if not matches else "execution.binding_ambiguous",
                f"operations.{operation_id}.execution.{contract_name}",
                f"expected exactly one {contract_name}; found {len(matches)}",
            )
        )
        return None
    return matches[0]
