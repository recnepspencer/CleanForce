"""Compile the complete, unambiguous response contract for one HTTP edge."""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel

from backend_platform.compiler.operations import CompiledOperation
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.definitions import HttpOperationDefinition
from backend_platform.http.problems import (
    MEDIA_TYPE_UNSUPPORTED_RESPONSE,
    PAYLOAD_TOO_LARGE_RESPONSE,
    platform_responses,
)


def response_diagnostics(
    edge: HttpOperationDefinition,
    operation: CompiledOperation,
) -> tuple[CompilationDiagnostic, ...]:
    reserved = {status for status, _ in platform_responses(operation)}
    if edge.input_location.value == "multipart":
        reserved.update({PAYLOAD_TOO_LARGE_RESPONSE[0], MEDIA_TYPE_UNSUPPORTED_RESPONSE[0]})
    declared = [edge.success_status, *(item.status for item in operation.definition.problems)]
    diagnostics: list[CompilationDiagnostic] = []
    for problem in operation.definition.problems:
        if not issubclass(problem.contract, BaseModel):
            diagnostics.append(
                _diagnostic(
                    "http.problem_schema_missing",
                    edge,
                    f"problem {problem.problem_id!r} has no JSON schema contract",
                )
            )
        if problem.status in {204, 205}:
            diagnostics.append(
                _diagnostic(
                    "http.problem_body_forbidden",
                    edge,
                    f"{problem.status} cannot carry problem contract {problem.problem_id!r}",
                )
            )
        if not 400 <= problem.status <= 599:
            diagnostics.append(
                _diagnostic(
                    "http.problem_status_invalid",
                    edge,
                    f"problem status {problem.status} must be between 400 and 599",
                )
            )
    for status, count in Counter(declared).items():
        problem_contracts = {
            item.contract for item in operation.definition.problems if item.status == status
        }
        if count > 1 and (status == edge.success_status or len(problem_contracts) > 1):
            diagnostics.append(_diagnostic("http.problem_status_ambiguous", edge, str(status)))
        if status in reserved:
            diagnostics.append(
                _diagnostic(
                    "http.problem_status_reserved",
                    edge,
                    f"{status} is reserved for platform problems",
                )
            )
    return tuple(diagnostics)


def response_contracts(
    edge: HttpOperationDefinition,
    operation: CompiledOperation,
) -> tuple[tuple[int, type[object]], ...]:
    multipart = (
        (PAYLOAD_TOO_LARGE_RESPONSE, MEDIA_TYPE_UNSUPPORTED_RESPONSE)
        if edge.input_location.value == "multipart"
        else ()
    )
    problem_contracts = tuple(
        dict.fromkeys((item.status, item.contract) for item in operation.definition.problems)
    )
    return (
        (edge.success_status, operation.definition.output_contract),
        *problem_contracts,
        *platform_responses(operation),
        *multipart,
    )


def _diagnostic(
    code: str,
    edge: HttpOperationDefinition,
    message: str,
) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"http.{edge.operation_id}", message)


__all__ = ["response_contracts", "response_diagnostics"]
