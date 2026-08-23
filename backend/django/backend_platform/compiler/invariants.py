"""Compiler rules for durable invariants.

Split out of `topology` rather than added to it. `_validate_ownership` was
already checking invariant ownership under a name that promised only ownership,
and the enforcement rule below is not an ownership question at all — it is a
question about where a constraint lives. One module now owns both, which is also
what keeps `topology` inside the file-size law with room to grow.

The enforcement rule is the compiler half of the locked decision: an invariant
expressible as a PostgreSQL `UNIQUE`, `NOT NULL`, `CHECK`, foreign-key or
exclusion constraint *is* enforced there. Declaring the constraint and then
choosing application enforcement is refused — that combination says the author
knew the database could state it and decided a Python check would do, which is a
race the check loses under exactly the concurrency the invariant exists for.
"""

from __future__ import annotations

from typing import get_type_hints

from backend_platform.application.definitions import (
    ApplicationInvariantMechanism,
    DomainDefinition,
    DurableInvariantDefinition,
)
from backend_platform.application.executable_semantics import annotation_identity
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations.definitions import ConcurrencyPosture, OperationDefinition
from backend_platform.persistence.invariants import (
    EXPRESSIBLE_IN_POSTGRESQL,
    DurableEnforcement,
)


def validate_invariants(
    domains: tuple[DomainDefinition, ...],
    authority_claims: dict[str, tuple[str, ...]],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    operations = tuple(operation for domain in domains for operation in domain.operations)
    for domain in domains:
        for invariant in domain.invariants:
            if invariant.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic(
                        "invariant.owner_mismatch", invariant.invariant_id, domain.domain_id
                    )
                )
            if domain.domain_id not in authority_claims.get(invariant.authority_id, ()):
                diagnostics.append(
                    _diagnostic(
                        "invariant.foreign_authority",
                        invariant.invariant_id,
                        invariant.authority_id,
                    )
                )
            constraint = invariant.constraint
            if (
                constraint is not None
                and constraint.kind in EXPRESSIBLE_IN_POSTGRESQL
                and invariant.enforcement is not DurableEnforcement.DATABASE
            ):
                diagnostics.append(
                    _diagnostic(
                        "invariant.expressible_but_unenforced",
                        invariant.invariant_id,
                        f"{constraint.kind.value} on {constraint.table} is expressible in "
                        "PostgreSQL and must be enforced there",
                    )
                )
            if invariant.enforcement is DurableEnforcement.APPLICATION:
                _validate_application_proof(
                    invariant,
                    operations,
                    diagnostics,
                )


def _validate_application_proof(
    invariant: DurableInvariantDefinition,
    operations: tuple[OperationDefinition, ...],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    invariant_id = invariant.invariant_id
    proof = invariant.application_proof
    if proof is None:
        return
    affected = {
        operation.operation_id: operation
        for operation in operations
        if operation.write_safety is not None
        and invariant_id in operation.write_safety.affected_invariants
    }
    if not affected or not proof.rationale.strip() or set(proof.operation_ids) != set(affected):
        diagnostics.append(
            _diagnostic(
                "invariant.application_proof_incomplete",
                invariant_id,
                "application enforcement must name every affecting operation and a rationale",
            )
        )
        return
    if any(
        operation.write_safety is None
        or operation.write_safety.concurrency_key_field != proof.coordinate_key_field
        or _coordinate_contract(operation, proof.coordinate_key_field)
        != annotation_identity(proof.coordinate_contract)
        for operation in affected.values()
    ):
        diagnostics.append(
            _diagnostic(
                "invariant.application_coordinate_mismatch",
                invariant_id,
                "all affecting operations must use the proof's canonical key field and contract",
            )
        )
        return
    expected = {
        ApplicationInvariantMechanism.OPTIMISTIC: ConcurrencyPosture.OPTIMISTIC,
        ApplicationInvariantMechanism.SERIALIZED: ConcurrencyPosture.SERIALIZED,
    }[proof.mechanism]
    if any(
        operation.write_safety is None or operation.write_safety.concurrency is not expected
        for operation in affected.values()
    ):
        diagnostics.append(
            _diagnostic(
                "invariant.application_proof_mismatch",
                invariant_id,
                f"all affecting operations must declare {expected.value} concurrency",
            )
        )


def _coordinate_contract(operation: OperationDefinition, field_name: str) -> object:
    model_fields = getattr(operation.input_contract, "model_fields", {})
    field = model_fields.get(field_name)
    if field is not None:
        return annotation_identity(field.rebuild_annotation())
    try:
        annotation = get_type_hints(operation.input_contract, include_extras=True).get(field_name)
    except Exception:  # noqa: BLE001 - unresolved contracts do not prove a coordinate
        annotation = None
    if annotation is not None:
        return annotation_identity(annotation)
    return None


def _diagnostic(code: str, location: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code=code, location=location, message=message)


__all__ = ["validate_invariants"]
