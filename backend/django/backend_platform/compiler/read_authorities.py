"""Prove the read half of the authority ledger at application compile time.

Writes are validated per domain because a mutation may only write what its
own domain owns. Reads legitimately cross domains — rendering another
domain's records is normal — so a read can only be proven against the whole
topology, where every admitted authority object is visible. That is why this
check lives beside the application compiler instead of inside the per-domain
constructors.
"""

from __future__ import annotations

from backend_platform.application.definitions import AuthorityDefinition
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations.definitions import OperationDefinition, OperationKind

_CORRECTIONS = {
    "operation.query_reads_missing": (
        "declare query=QueryPosture(reads=(...)) naming every authority this query renders"
    ),
    "operation.mutation_reads_forbidden": (
        "remove the read posture; invalidation is derived from the mutation's writes"
    ),
    "authority.foreign_read": (
        "reference the exact AuthorityDefinition object admitted by its owning domain"
    ),
}


def validate_read_authorities(
    operation: OperationDefinition,
    admitted_authorities: tuple[AuthorityDefinition, ...],
) -> tuple[CompilationDiagnostic, ...]:
    if operation.kind is OperationKind.MUTATION:
        if not operation.read_authorities:
            return ()
        return (
            _diagnostic(
                "operation.mutation_reads_forbidden",
                operation,
                "mutations cannot declare read authorities",
            ),
        )
    if not operation.read_authorities:
        return (
            _diagnostic(
                "operation.query_reads_missing",
                operation,
                "queries must declare the authorities they read",
            ),
        )
    admitted_objects = {id(item) for item in admitted_authorities}
    admitted_ids = {item.authority_id for item in admitted_authorities}
    diagnostics: list[CompilationDiagnostic] = []
    for authority in operation.read_authority_definitions:
        if id(authority) in admitted_objects:
            continue
        if authority.authority_id not in admitted_ids:
            diagnostics.append(
                _diagnostic(
                    "authority.foreign_read",
                    operation,
                    f"read authority {authority.authority_id!r} is not admitted "
                    "by any domain in this application",
                )
            )
        else:
            diagnostics.append(
                _diagnostic(
                    "authority.foreign_read",
                    operation,
                    f"read authority {authority.authority_id!r} is not the exact "
                    "object admitted by its owning domain",
                )
            )
    return tuple(diagnostics)


def _diagnostic(
    code: str,
    operation: OperationDefinition,
    message: str,
) -> CompilationDiagnostic:
    return CompilationDiagnostic(
        code,
        f"operations.{operation.operation_id}",
        message,
        source=operation.source,
        correction=_CORRECTIONS[code],
    )


__all__ = ["validate_read_authorities"]
