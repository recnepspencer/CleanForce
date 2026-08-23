"""Whether a transport edge may be retried, and whether its operation can survive it.

`compiler/operations.py` already refuses a *mutation* that declares
`RetryPosture.SAFE` without an idempotency posture. That rule never reaches the
transport, and the transport is where retries actually come from: a proxy
resends a `PUT` after a timeout, a client library retries on 502, a user
double-submits. An operation can be honestly non-retryable and still be exposed
on an edge the whole internet believes is safe to repeat.

Two rules, in opposite directions.

An edge that may be retried needs an operation that can absorb the repeat —
`RetryPosture.SAFE` and idempotency. Binding is compiled from the complete input
contract, so body, query, and exact-path models all carry a declared key; the
compiler does not guess reachability from input location alone.

And a `PUT` or `DELETE` edge cannot declare itself un-retryable. HTTP already
assigns those methods idempotent semantics; infrastructure retries them without
asking. Letting an author opt out would record a promise the network does not
honour.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from backend_platform.compiler.operations import CompiledOperation
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations.definitions import OperationKind, RetryPosture


class EdgeRetry(StrEnum):
    NEVER = "never"
    CLIENT_MAY_RETRY = "client_may_retry"


@dataclass(frozen=True, slots=True)
class HttpMethodSemantics:
    safe: bool
    inherently_retryable: bool


METHOD_SEMANTICS = {
    "GET": HttpMethodSemantics(safe=True, inherently_retryable=True),
    "POST": HttpMethodSemantics(safe=False, inherently_retryable=False),
    "PUT": HttpMethodSemantics(safe=False, inherently_retryable=True),
    "PATCH": HttpMethodSemantics(safe=False, inherently_retryable=False),
    "DELETE": HttpMethodSemantics(safe=False, inherently_retryable=True),
}
"""The complete method vocabulary accepted by ``HttpMethod``."""


def edge_retry_diagnostics(
    operation: CompiledOperation,
    retry: EdgeRetry,
    method: str,
) -> tuple[CompilationDiagnostic, ...]:
    operation_id = operation.definition.operation_id
    semantics = METHOD_SEMANTICS[method]
    if operation.definition.kind is OperationKind.MUTATION and semantics.safe:
        return (
            _diagnostic(
                "http.safe_method_mutation",
                operation_id,
                f"{method} cannot expose a mutation operation",
            ),
        )
    if (
        operation.definition.kind is OperationKind.MUTATION
        and semantics.inherently_retryable
        and retry is EdgeRetry.NEVER
    ):
        return (
            _diagnostic(
                "http.edge_retry_understated",
                operation_id,
                f"{method} is retried by HTTP infrastructure and cannot declare {retry.value!r}",
            ),
        )
    if retry is EdgeRetry.NEVER:
        return ()
    if operation.definition.kind is not OperationKind.MUTATION:
        return ()
    return _incompatibility(operation, method)


def _incompatibility(
    operation: CompiledOperation,
    method: str,
) -> tuple[CompilationDiagnostic, ...]:
    operation_id = operation.definition.operation_id
    posture = operation.definition.write_safety
    if posture is None or posture.retry is RetryPosture.NEVER:
        return (
            _diagnostic(
                "http.edge_retry_incompatible",
                operation_id,
                f"{method} edge may be retried, but the operation declares retry never",
            ),
        )
    idempotency = posture.idempotency
    if posture.retry is RetryPosture.SAFE and idempotency is None:
        return (
            _diagnostic(
                "http.edge_retry_incompatible",
                operation_id,
                f"{method} edge may be retried, but the operation declares no idempotency",
            ),
        )
    return ()


def _diagnostic(code: str, operation_id: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"http.{operation_id}", message)


__all__ = [
    "METHOD_SEMANTICS",
    "EdgeRetry",
    "HttpMethodSemantics",
    "edge_retry_diagnostics",
]
