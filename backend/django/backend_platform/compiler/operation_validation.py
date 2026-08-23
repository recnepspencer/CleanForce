from __future__ import annotations

import inspect
from collections import Counter
from typing import get_type_hints

from backend_platform.application.definitions import DurableInvariantDefinition
from backend_platform.authorization import AuthorizationPlanDefinition, PolicyPosture
from backend_platform.compiler.invariant_bindings import validate_invariant_bindings
from backend_platform.dependencies.compiler import CompiledDependency
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations.definitions import (
    ConcurrencyPosture,
    IdempotencyKeySource,
    IdempotencyPosture,
    OperationDefinition,
    OperationKind,
    RetryPosture,
    TransactionPosture,
    WriteSafetyPosture,
)


def validate_authorization_posture(
    operation: OperationDefinition,
    plan: AuthorizationPlanDefinition,
) -> tuple[CompilationDiagnostic, ...]:
    if operation.kind is OperationKind.MUTATION and plan.posture is PolicyPosture.VISIBILITY:
        return (
            diagnostic(
                "authorization.posture_mismatch",
                operation,
                f"mutation is authorized by visibility plan {plan.policy_id!r}",
            ),
        )
    return ()


def validate_operation_contract(
    operation: OperationDefinition,
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    try:
        hints = get_type_hints(operation.handler)
    except Exception as exc:  # noqa: BLE001 - all unresolved annotations are invalid
        return (diagnostic("operation.unresolvable_contract", operation, str(exc)),)
    parameters = tuple(inspect.signature(operation.handler).parameters.values())
    if parameters:
        annotation = hints.get(parameters[0].name)
        if getattr(annotation, "__args__", ()) != (operation.input_contract,):
            diagnostics.append(
                diagnostic(
                    "operation.input_mismatch",
                    operation,
                    "handler input differs from declared input contract",
                )
            )
    if hints.get("return") is not operation.output_contract:
        diagnostics.append(
            diagnostic(
                "operation.output_mismatch",
                operation,
                "handler return differs from declared output contract",
            )
        )
    if not operation.authorization_id:
        diagnostics.append(
            diagnostic(
                "operation.authorization_missing",
                operation,
                "authorization posture is required",
            )
        )
    diagnostics.extend(_problem_identity_diagnostics(operation))
    diagnostics.extend(
        diagnostic(
            "operation.domain_problem_uses_reserved_status",
            operation,
            f"{problem.problem_id} uses platform-reserved HTTP 409; use 422 for business conflicts",
        )
        for problem in operation.problems
        if problem.status == 409
    )
    if operation.kind is OperationKind.MUTATION and not operation.audit_event:
        diagnostics.append(
            diagnostic(
                "operation.audit_missing",
                operation,
                "mutations require an audit event",
            )
        )
    return tuple(diagnostics)


def _problem_identity_diagnostics(
    operation: OperationDefinition,
) -> tuple[CompilationDiagnostic, ...]:
    return tuple(
        diagnostic(
            "operation.problem_identity_ambiguous",
            operation,
            problem_id,
        )
        for problem_id, count in Counter(item.problem_id for item in operation.problems).items()
        if count > 1
    )


def validate_write_safety(
    operation: OperationDefinition,
    dependencies: tuple[CompiledDependency, ...],
    invariants: tuple[DurableInvariantDefinition, ...],
) -> tuple[CompilationDiagnostic, ...]:
    posture = operation.write_safety
    if operation.kind is OperationKind.QUERY:
        if posture is None:
            return ()
        return (
            diagnostic(
                "operation.query_write_safety",
                operation,
                "queries cannot declare mutation posture",
            ),
        )
    if posture is None:
        return (
            diagnostic(
                "operation.write_safety_missing",
                operation,
                "mutations require complete write-safety posture",
            ),
        )
    diagnostics: list[CompilationDiagnostic] = []
    if posture.transaction is not TransactionPosture.REQUIRED:
        diagnostics.append(
            diagnostic(
                "operation.transaction_missing",
                operation,
                "mutations must declare a transaction",
            )
        )
    if posture.retry is RetryPosture.SAFE and posture.idempotency is None:
        diagnostics.append(
            diagnostic(
                "operation.retry_without_idempotency",
                operation,
                "retryable mutations require idempotency",
            )
        )
    if posture.retry is RetryPosture.NATURALLY_IDEMPOTENT and posture.idempotency is not None:
        diagnostics.append(
            diagnostic(
                "operation.natural_retry_with_replay_store",
                operation,
                "naturally idempotent mutations must execute against current state",
            )
        )
    input_fields = _input_fields(operation)
    diagnostics.extend(_validate_idempotency(operation, posture, input_fields))
    diagnostics.extend(_validate_concurrency(operation, posture, input_fields))
    diagnostics.extend(validate_invariant_bindings(operation, posture, dependencies, invariants))
    return tuple(diagnostics)


def _input_fields(operation: OperationDefinition) -> set[str]:
    fields = set(getattr(operation.input_contract, "model_fields", {}))
    fields.update(getattr(operation.input_contract, "__dataclass_fields__", {}))
    for field_name, field in getattr(operation.input_contract, "model_fields", {}).items():
        nested = field.annotation
        nested_fields = getattr(nested, "model_fields", {})
        fields.update(f"{field_name}.{name}" for name in nested_fields)
    return fields


def _validate_idempotency(
    operation: OperationDefinition,
    posture: WriteSafetyPosture,
    input_fields: set[str],
) -> tuple[CompilationDiagnostic, ...]:
    idempotency = posture.idempotency
    if idempotency is None:
        return ()
    if idempotency.key_source is IdempotencyKeySource.CANONICAL_INPUT:
        return _validate_canonical_idempotency(operation, idempotency)
    if idempotency.key_field is None:
        return (
            diagnostic(
                "operation.idempotency_key_missing",
                operation,
                "field idempotency requires a key field",
            ),
        )
    if idempotency.key_field not in input_fields:
        return (
            diagnostic(
                "operation.idempotency_key_missing",
                operation,
                idempotency.key_field,
            ),
        )
    return _validate_field_idempotency(operation, idempotency)


def _validate_canonical_idempotency(
    operation: OperationDefinition,
    idempotency: IdempotencyPosture,
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    if idempotency.key_field is not None or idempotency.key_contract is not str:
        diagnostics.append(
            diagnostic(
                "operation.idempotency_canonical_key_invalid",
                operation,
                "canonical-input idempotency requires a string digest and no field",
            )
        )
    diagnostics.extend(_replay_contract_diagnostics(operation, idempotency))
    return tuple(diagnostics)


def _validate_field_idempotency(
    operation: OperationDefinition,
    idempotency: IdempotencyPosture,
) -> tuple[CompilationDiagnostic, ...]:
    assert idempotency.key_field is not None
    try:
        key_type = get_type_hints(operation.input_contract).get(idempotency.key_field)
    except Exception:  # noqa: BLE001 - unresolved contracts are incompatible
        key_type = None
    diagnostics: list[CompilationDiagnostic] = []
    if key_type is not idempotency.key_contract:
        diagnostics.append(
            diagnostic(
                "operation.idempotency_key_mismatch",
                operation,
                idempotency.key_field,
            )
        )
    diagnostics.extend(_replay_contract_diagnostics(operation, idempotency))
    return tuple(diagnostics)


def _replay_contract_diagnostics(
    operation: OperationDefinition,
    idempotency: IdempotencyPosture,
) -> tuple[CompilationDiagnostic, ...]:
    if idempotency.replay_contract is operation.output_contract:
        return ()
    return (
        diagnostic(
            "operation.idempotency_replay_mismatch",
            operation,
            operation.output_contract.__qualname__,
        ),
    )


def _validate_concurrency(
    operation: OperationDefinition,
    posture: WriteSafetyPosture,
    input_fields: set[str],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    token_field = posture.concurrency_token_field
    key_field = posture.concurrency_key_field
    if posture.concurrency is ConcurrencyPosture.NONE:
        if token_field is not None:
            diagnostics.append(
                diagnostic(
                    "operation.concurrency_token_forbidden",
                    operation,
                    token_field,
                )
            )
        if key_field is not None:
            diagnostics.append(
                diagnostic(
                    "operation.concurrency_key_forbidden",
                    operation,
                    key_field,
                )
            )
        return tuple(diagnostics)
    if posture.concurrency is ConcurrencyPosture.SERIALIZED and token_field is not None:
        diagnostics.append(
            diagnostic(
                "operation.concurrency_token_forbidden",
                operation,
                token_field,
            )
        )
    if posture.concurrency is ConcurrencyPosture.OPTIMISTIC:
        diagnostics.extend(_optimistic_token_diagnostics(operation, token_field, input_fields))
    if not key_field or key_field not in input_fields:
        diagnostics.append(
            diagnostic(
                "operation.concurrency_key_missing",
                operation,
                str(key_field),
            )
        )
    return tuple(diagnostics)


def _optimistic_token_diagnostics(
    operation: OperationDefinition,
    token_field: str | None,
    input_fields: set[str],
) -> tuple[CompilationDiagnostic, ...]:
    if not token_field or token_field not in input_fields:
        return (
            diagnostic(
                "operation.concurrency_token_missing",
                operation,
                str(token_field),
            ),
        )
    token_type = _input_field_type(operation.input_contract, token_field)
    if token_type is int:
        return ()
    return (
        diagnostic(
            "operation.concurrency_token_type_invalid",
            operation,
            token_field,
        ),
    )


def _input_field_type(input_contract: type[object], field_path: str) -> object | None:
    current: object = input_contract
    for field_name in field_path.split("."):
        try:
            hints = get_type_hints(current)
        except Exception:  # noqa: BLE001 - unresolved is not an integer contract
            return None
        current = hints.get(field_name)
        if current is None:
            return None
    return current


_CORRECTIONS = {
    "authorization.posture_mismatch": "reference a command authorization plan",
    "operation.audit_missing": "declare mutation=MutationPosture(..., audit=AuditDefinition(...))",
    "operation.authorization_missing": "reference the operation's AuthorizationPlanDefinition",
    "operation.concurrency_key_forbidden": "remove concurrency_key_field",
    "operation.concurrency_key_missing": "name an input field that coordinates the write",
    "operation.concurrency_token_forbidden": "remove concurrency_token_field",
    "operation.concurrency_token_missing": "name the optimistic token input field",
    "operation.concurrency_token_type_invalid": "make the optimistic token field an int",
    "operation.domain_problem_uses_reserved_status": "set the business problem status to 422",
    "operation.idempotency_canonical_key_invalid": "use str with no key_field for canonical input",
    "operation.idempotency_key_mismatch": "match key_contract to the declared input field type",
    "operation.idempotency_key_missing": "name a declared idempotency input field",
    "operation.idempotency_replay_mismatch": "use the operation output as replay_contract",
    "operation.input_mismatch": "annotate the first handler argument as AuthorizationProof[Input]",
    "operation.natural_retry_with_replay_store": "remove replay-store idempotency posture",
    "operation.output_mismatch": "make the handler return annotation match output",
    "operation.problem_identity_ambiguous": "publish each ProblemDefinition once",
    "operation.query_write_safety": "use QueryOperationDefinition without mutation posture",
    "operation.retry_without_idempotency": "declare idempotency or choose a non-retry posture",
    "operation.transaction_missing": "use the required transaction posture",
    "operation.unresolvable_contract": "replace unresolved handler annotations with public types",
    "operation.write_safety_missing": "use MutationOperationDefinition with MutationPosture",
}


def diagnostic(
    code: str,
    operation: OperationDefinition,
    message: str,
) -> CompilationDiagnostic:
    return CompilationDiagnostic(
        code,
        f"operations.{operation.operation_id}",
        message,
        source=operation.source,
        correction=_CORRECTIONS.get(code, "repair the declaration at this boundary"),
    )


__all__ = [
    "diagnostic",
    "validate_authorization_posture",
    "validate_operation_contract",
    "validate_write_safety",
]
