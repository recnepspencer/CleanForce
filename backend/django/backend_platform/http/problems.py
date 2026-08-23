"""How a failed operation becomes a response, decided without a transport.

Three outcomes are not two. A declared problem is the operation keeping its
public contract; a denial is the authorization plan doing its job; anything else
is the platform failing in a way nobody documented. The old adapter collapsed
the third into `except Exception: return 500`, so a bug in the executor and a
deliberate 500 were the same response with the same code.

Rendering lives here rather than in the Django adapter because the interesting
decision — which of the three this is, and whether the payload actually matches
the contract the operation declared — is not a transport question, and proving
it should not require a Ninja test client.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast

from pydantic import BaseModel

from backend_platform.compiler.operations import CompiledOperation
from backend_platform.execution import AuthorizationDenied
from backend_platform.http.request_errors import (
    RequestBindingError,
    RequestMediaTypeUnsupported,
    RequestPayloadTooLarge,
)
from backend_platform.operations import (
    ConcurrencyPosture,
    MutationOperationDefinition,
    OperationProblem,
    QueryOperationDefinition,
)
from backend_platform.persistence import ConcurrencyConflict, IdempotencyKeyConflict
from backend_platform.request_diagnostics import RequestValidationProblem


class PlatformProblem(BaseModel):
    detail: str
    code: str


class AuthenticationRequired(RuntimeError):
    """The HTTP identity boundary could not admit an authenticated subject."""


class IdempotencyConflictProblem(BaseModel):
    detail: str = "The idempotency key was already used for a different request."
    code: Literal["idempotency_key_conflict"] = "idempotency_key_conflict"


class ConcurrencyConflictProblem(BaseModel):
    detail: str = "The resource changed after this request was prepared."
    code: Literal["concurrency_conflict"] = "concurrency_conflict"


AUTHORIZATION_DENIED = PlatformProblem(
    detail="Operation is not permitted.",
    code="authorization_denied",
)
UNDECLARED_FAILURE = PlatformProblem(
    detail="Operation failed.",
    code="operation_failed",
)
UNDECLARED_PROBLEM_CONTRACT = PlatformProblem(
    detail="Operation emitted an undeclared problem.",
    code="operation_problem_contract_mismatch",
)
AUTHENTICATION_REQUIRED = PlatformProblem(
    detail="Authentication required",
    code="authentication_required",
)
REQUEST_PAYLOAD_TOO_LARGE = PlatformProblem(
    detail="Request payload exceeds the compiled byte bound.",
    code="request_payload_too_large",
)
REQUEST_MEDIA_TYPE_UNSUPPORTED = PlatformProblem(
    detail="Request media type is not supported by this operation.",
    code="request_media_type_unsupported",
)
IDEMPOTENCY_KEY_CONFLICT = IdempotencyConflictProblem()
CONCURRENCY_CONFLICT = ConcurrencyConflictProblem()

PLATFORM_RESPONSES: tuple[tuple[int, type[BaseModel]], ...] = (
    (400, RequestValidationProblem),
    (401, PlatformProblem),
    (403, PlatformProblem),
    (500, PlatformProblem),
)
IDEMPOTENCY_RESPONSE = (409, IdempotencyConflictProblem)
CONCURRENCY_RESPONSE = (412, ConcurrencyConflictProblem)
PAYLOAD_TOO_LARGE_RESPONSE = (413, PlatformProblem)
MEDIA_TYPE_UNSUPPORTED_RESPONSE = (415, PlatformProblem)
"""Responses every compiled route can produce regardless of what it declares.

They are listed once, here, so the OpenAPI projection and the compiled response
table cannot disagree about which statuses the platform itself can emit.
"""


@dataclass(frozen=True, slots=True)
class RenderedProblem:
    status: int
    payload: BaseModel
    declared: bool


def classify_failure(error: BaseException, operation: CompiledOperation) -> RenderedProblem:
    """Which response a failed execution earns.

    A problem whose payload does not satisfy the contract it names is *not* the
    declared problem. Rendering it at the declared status would let an operation
    claim a documented failure while returning something the client's generated
    types cannot parse.
    """

    if isinstance(error, AuthorizationDenied):
        denial = operation.authorization.definition.denial
        if (
            denial.status == 403
            and denial.detail == AUTHORIZATION_DENIED.detail
            and denial.code == AUTHORIZATION_DENIED.code
        ):
            return RenderedProblem(403, AUTHORIZATION_DENIED, declared=True)
        return RenderedProblem(
            denial.status,
            PlatformProblem(detail=denial.detail, code=denial.code),
            declared=True,
        )
    if isinstance(error, AuthenticationRequired):
        return RenderedProblem(401, AUTHENTICATION_REQUIRED, declared=True)
    if isinstance(error, RequestPayloadTooLarge):
        return RenderedProblem(413, REQUEST_PAYLOAD_TOO_LARGE, declared=True)
    if isinstance(error, RequestMediaTypeUnsupported):
        return RenderedProblem(415, REQUEST_MEDIA_TYPE_UNSUPPORTED, declared=True)
    if isinstance(error, RequestBindingError):
        problem = error.problem
        if isinstance(problem, RequestValidationProblem):
            return RenderedProblem(400, problem, declared=True)
        return RenderedProblem(500, UNDECLARED_FAILURE, declared=False)
    if isinstance(error, IdempotencyKeyConflict):
        posture = operation.definition.write_safety
        if posture is not None and posture.idempotency is not None:
            return RenderedProblem(409, IDEMPOTENCY_KEY_CONFLICT, declared=True)
        return RenderedProblem(500, UNDECLARED_FAILURE, declared=False)
    if isinstance(error, ConcurrencyConflict):
        posture = operation.definition.write_safety
        if posture is not None and posture.concurrency is not ConcurrencyPosture.NONE:
            return RenderedProblem(412, CONCURRENCY_CONFLICT, declared=True)
        return RenderedProblem(500, UNDECLARED_FAILURE, declared=False)
    if isinstance(error, OperationProblem):
        return _declared_problem(error, operation)
    return RenderedProblem(500, UNDECLARED_FAILURE, declared=False)


def _declared_problem(error: OperationProblem, operation: CompiledOperation) -> RenderedProblem:
    definition = next(
        (item for item in operation.definition.problems if item.problem_id == error.problem_id),
        None,
    )
    typed_operation = isinstance(
        operation.definition,
        (QueryOperationDefinition, MutationOperationDefinition),
    )
    if (
        definition is None
        or not isinstance(error.payload, definition.contract)
        or (typed_operation and error.definition is not definition)
        or (definition.code is not None and getattr(error.payload, "code", None) != definition.code)
    ):
        return RenderedProblem(500, UNDECLARED_PROBLEM_CONTRACT, declared=False)
    return RenderedProblem(definition.status, cast(BaseModel, error.payload), declared=True)


def platform_responses(operation: CompiledOperation) -> tuple[tuple[int, type[BaseModel]], ...]:
    """Only the platform failures this operation can actually produce."""

    posture = operation.definition.write_safety
    responses = list(PLATFORM_RESPONSES)
    if posture is not None and posture.idempotency is not None:
        responses.append(IDEMPOTENCY_RESPONSE)
    if posture is not None and posture.concurrency is not ConcurrencyPosture.NONE:
        responses.append(CONCURRENCY_RESPONSE)
    return tuple(responses)
