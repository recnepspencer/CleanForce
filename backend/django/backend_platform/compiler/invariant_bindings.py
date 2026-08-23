"""Bidirectional invariant coverage at one operation's dependency boundary."""

from backend_platform.application import (
    CapabilityKind,
    DurableInvariantDefinition,
)
from backend_platform.dependencies.compiler import CompiledDependency
from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.operations import OperationDefinition, WriteSafetyPosture


def validate_invariant_bindings(
    operation: OperationDefinition,
    posture: WriteSafetyPosture,
    dependencies: tuple[CompiledDependency, ...],
    invariants: tuple[DurableInvariantDefinition, ...],
) -> tuple[CompilationDiagnostic, ...]:
    if operation.written_authority_definitions:
        return _validate_typed_effects(operation, posture, dependencies, invariants)
    diagnostics: list[CompilationDiagnostic] = []
    by_id = {item.invariant_id: item for item in invariants}
    proved = {item for dependency in dependencies for item in dependency.binding.proves_invariants}
    declared = set(posture.affected_invariants)
    if len(declared) != len(posture.affected_invariants):
        diagnostics.append(
            _diagnostic(
                "operation.invariant_effect_ambiguous",
                operation,
                "affected invariant identities must be unique",
            )
        )
    for invariant_id in posture.affected_invariants:
        invariant = by_id.get(invariant_id)
        if invariant is None:
            diagnostics.append(_diagnostic("operation.unknown_invariant", operation, invariant_id))
        elif invariant_id not in proved:
            diagnostics.append(_diagnostic("operation.invariant_unproved", operation, invariant_id))
        if invariant is not None and _foreign_command_missing(
            operation,
            invariant,
            invariant_id,
            dependencies,
        ):
            diagnostics.append(
                _diagnostic("operation.foreign_invariant_command_missing", operation, invariant_id)
            )
    return tuple(diagnostics)


def _validate_typed_effects(
    operation: OperationDefinition,
    posture: WriteSafetyPosture,
    dependencies: tuple[CompiledDependency, ...],
    invariants: tuple[DurableInvariantDefinition, ...],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    supported_writes = {
        authority_id
        for dependency in dependencies
        for authority_id in dependency.binding.writes_authorities
    }
    supported_proofs = {
        invariant_id
        for dependency in dependencies
        for invariant_id in dependency.binding.proves_invariants
    }
    declared_writes = set(operation.written_authorities)
    declared_invariants = set(posture.affected_invariants)
    by_id = {item.invariant_id: item for item in invariants}
    for authority_id in sorted(declared_writes - supported_writes):
        diagnostics.append(
            _diagnostic("operation.write_authority_unbound", operation, authority_id)
        )
    for invariant_id in sorted(declared_invariants):
        invariant = by_id.get(invariant_id)
        if invariant is None:
            diagnostics.append(_diagnostic("operation.unknown_invariant", operation, invariant_id))
            continue
        if invariant.authority_id not in declared_writes:
            diagnostics.append(
                _diagnostic(
                    "operation.invariant_authority_undeclared",
                    operation,
                    invariant.authority_id,
                )
            )
        if invariant_id not in supported_proofs:
            diagnostics.append(_diagnostic("operation.invariant_unproved", operation, invariant_id))
        if _foreign_command_missing(
            operation,
            invariant,
            invariant_id,
            dependencies,
        ):
            diagnostics.append(
                _diagnostic(
                    "operation.foreign_invariant_command_missing",
                    operation,
                    invariant_id,
                )
            )
    return tuple(diagnostics)


def _foreign_command_missing(
    operation: OperationDefinition,
    invariant: DurableInvariantDefinition,
    invariant_id: str,
    dependencies: tuple[CompiledDependency, ...],
) -> bool:
    return invariant.owner_domain != operation.owner_domain and not any(
        dependency.capability is not None
        and dependency.capability.owner_domain == invariant.owner_domain
        and dependency.capability.kind is CapabilityKind.COMMAND
        and invariant.authority_id in dependency.binding.writes_authorities
        and invariant_id in dependency.binding.proves_invariants
        for dependency in dependencies
    )


def _diagnostic(
    code: str,
    operation: OperationDefinition,
    message: str,
) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"operations.{operation.operation_id}", message)


__all__ = ["validate_invariant_bindings"]
