"""Running one compiled operation, in the order the platform declares.

`bind -> validate -> load facts -> authorize -> begin transaction -> handle ->
project -> audit/outbox -> commit`. Queries use the subset appropriate to their
posture and never acquire a write transaction. Rendering belongs to the
transport adapter; an operation trace never claims that an HTTP response was
rendered before the adapter has received the outcome.

The ordering that matters most is not in the phase list: mutation ports are
materialized inside `_invoke`, which cannot be entered without an
`AuthorizationProof`, and a proof cannot be constructed without an allowed
decision. "A mutation cannot perform domain effects before authorization" is
therefore a property of what is constructible rather than of where the
authorization check happens to sit in this file. Moving the check would not
weaken it; deleting the proof would not compile.
"""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

from backend_platform.authorization import AuthorizationDecision
from backend_platform.compiler.operations import CompiledOperation
from backend_platform.execution.admission import (
    AdmittedInvocation,
    require_admitted_invocation,
)
from backend_platform.execution.mutations import MutationExecution, execute_mutation
from backend_platform.operations import OperationProblem
from backend_platform.operations.definitions import OperationKind
from backend_platform.persistence import OperationMeasurementRecord


@dataclass(frozen=True, slots=True)
class ExecutionTrace:
    phases: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExecutionOutcome:
    value: object
    trace: ExecutionTrace
    decision: AuthorizationDecision
    replayed: bool = False


class AuthorizationDenied(PermissionError):
    def __init__(self, decision: AuthorizationDecision) -> None:
        self.decision = decision
        super().__init__(decision.trace.policy_id)


class OutputContractViolation(TypeError):
    """A handler returned a value outside the contract it was compiled against.

    Raised from inside the transaction so the durable effects of a handler that
    broke its own contract roll back with it. Detecting this after the commit
    would leave the write and its audit record in place while the caller is told
    the operation failed.
    """

    def __init__(self, operation_id: str, value: object) -> None:
        self.operation_id = operation_id
        self.value = value
        super().__init__(
            f"{operation_id} returned {type(value).__qualname__}, "
            "which is outside its compiled output contract"
        )


def execute_admitted_invocation(
    candidate: object,
    expected_application_identity: str,
    *,
    started_at: float | None = None,
) -> ExecutionOutcome:
    """Execute only a deployment-issued, already-authorized invocation."""

    invocation = require_admitted_invocation(candidate, expected_application_identity)
    operation = invocation.material.operation
    began = perf_counter() if started_at is None else started_at
    phases: list[str] = [
        "admit",
        "validate",
        "load_authorization_facts",
        "authorize",
        "bind_operation_dependencies",
        "issue_admitted_invocation",
    ]
    try:
        result, replayed = _execute_admitted(invocation, phases, expected_application_identity)
        record_operation_measurement(operation, "success", _elapsed_ms(began))
        phases.extend(("measure", "complete"))
        return ExecutionOutcome(
            result,
            ExecutionTrace(tuple(phases)),
            invocation.material.decision,
            replayed,
        )
    except AuthorizationDenied as error:
        record_operation_measurement(
            operation,
            "denied",
            _elapsed_ms(began),
            _failure_class(error),
        )
        phases.append("measure_denial")
        raise
    except Exception as error:
        record_operation_measurement(
            operation,
            "failure",
            _elapsed_ms(began),
            _failure_class(error),
        )
        phases.append("measure_failure")
        raise


def _execute_admitted(
    candidate: object,
    phases: list[str],
    expected_application_identity: str,
) -> tuple[object, bool]:
    invocation = require_admitted_invocation(candidate, expected_application_identity)
    material = invocation.material
    operation = material.operation
    if operation.definition.kind is not OperationKind.MUTATION:
        return _invoke(invocation, phases), False
    return execute_mutation(
        MutationExecution(
            operation,
            material.value,
            material.context,
            material.proof,
            lambda: _invoke(invocation, phases),
            phases,
        )
    )


def record_operation_measurement(
    operation: CompiledOperation,
    outcome: str,
    duration_ms: float,
    failure_class: str | None = None,
) -> None:
    """Telemetry is observational and cannot change an admitted operation result."""

    try:
        operation.execution.measurement.record(
            OperationMeasurementRecord(
                operation.definition.operation_id,
                operation.definition.measurement_key or operation.definition.operation_id,
                outcome,
                duration_ms,
                failure_class,
                operation.definition.kind is OperationKind.MUTATION,
            )
        )
    except Exception:
        # A measurement adapter may report its own failure, but it is never a
        # second authority over an operation that already denied, failed, or
        # committed. Production adapters log and isolate this path as well.
        return


def _elapsed_ms(started_at: float) -> float:
    return max(0.0, (perf_counter() - started_at) * 1000.0)


def _failure_class(error: Exception) -> str:
    if isinstance(error, OperationProblem):
        code = getattr(error.payload, "code", "")
        if isinstance(code, str) and code.endswith("_not_found"):
            return "NotFoundError"
    return type(error).__name__


def _invoke(
    invocation: AdmittedInvocation,
    phases: list[str],
) -> object:
    """Materialize the operation's ports and run its handler.

    The proof is the parameter that makes this unreachable without an allowance.
    Binding the providers here rather than before the authorization check means
    there is no expression anywhere in this module that produces a mutation port
    from something other than an allowed decision.
    """

    phases.append("execute")
    material = invocation.material
    operation = material.operation
    result = operation.definition.handler(
        material.proof,
        *material.dependency_providers,
    )
    phases.append("check_output_contract")
    if not isinstance(result, operation.definition.output_contract):
        raise OutputContractViolation(operation.definition.operation_id, result)
    return result


__all__ = [
    "AuthorizationDenied",
    "ExecutionOutcome",
    "ExecutionTrace",
    "OutputContractViolation",
    "execute_admitted_invocation",
    "record_operation_measurement",
]
