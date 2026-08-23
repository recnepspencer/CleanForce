from __future__ import annotations

import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import get_origin, get_type_hints

from backend_platform.application.definitions import (
    AdapterBinding,
    CapabilityDefinition,
    CapabilityKind,
    DomainDefinition,
)
from backend_platform.diagnostics import CompilationDiagnostic


@dataclass(frozen=True, slots=True)
class DependencyRequirement:
    parameter_name: str
    contract: type[object]


@dataclass(frozen=True, slots=True)
class CompiledDependency:
    requirement: DependencyRequirement
    binding: AdapterBinding
    capability: CapabilityDefinition | None


@dataclass(frozen=True, slots=True)
class DependencyCompilationRequest:
    operation_id: str
    domain: DomainDefinition
    requirements: tuple[DependencyRequirement, ...]
    bindings: tuple[AdapterBinding, ...]
    capabilities: tuple[CapabilityDefinition, ...]


def contract_methods(contract: type[object]) -> tuple[str, ...]:
    """Return the callable surface of a port without executing descriptors."""

    return tuple(
        name
        for name, member in inspect.getmembers_static(contract)
        if not name.startswith("_")
        and (inspect.isfunction(member) or inspect.ismethoddescriptor(member))
    )


def handler_dependencies(
    handler: Callable[..., object],
    input_wrapper: type[object],
) -> tuple[DependencyRequirement, ...]:
    signature = inspect.signature(handler)
    hints = get_type_hints(handler)
    parameters = tuple(signature.parameters.values())
    if not parameters:
        raise TypeError("operation handler must accept an authorized input")
    annotation = hints.get(parameters[0].name, parameters[0].annotation)
    if get_origin(annotation) is not input_wrapper:
        raise TypeError("operation handler's first parameter must be AuthorizationProof[Input]")
    requirements: list[DependencyRequirement] = []
    for parameter in parameters[1:]:
        contract = hints.get(parameter.name, parameter.annotation)
        if contract is inspect.Parameter.empty or not isinstance(contract, type):
            raise TypeError(f"dependency {parameter.name!r} must have a concrete type annotation")
        if parameter.kind in {parameter.VAR_KEYWORD, parameter.VAR_POSITIONAL}:
            raise TypeError("operation handlers cannot use variadic dependencies")
        requirements.append(DependencyRequirement(parameter.name, contract))
    return tuple(requirements)


def compile_dependencies(
    request: DependencyCompilationRequest,
) -> tuple[tuple[CompiledDependency, ...], tuple[CompilationDiagnostic, ...]]:
    compiled: list[CompiledDependency] = []
    diagnostics: list[CompilationDiagnostic] = []
    for requirement in request.requirements:
        matches = tuple(
            binding for binding in request.bindings if binding.contract is requirement.contract
        )
        if len(matches) != 1:
            code = "dependency.missing" if not matches else "dependency.ambiguous"
            diagnostics.append(
                CompilationDiagnostic(
                    code,
                    f"operations.{request.operation_id}.dependencies.{requirement.parameter_name}",
                    f"expected exactly one binding for {requirement.contract.__qualname__}; found {len(matches)}",
                )
            )
            continue
        capability = next(
            (item for item in request.capabilities if item.contract is requirement.contract),
            None,
        )
        binding = matches[0]
        foreign = binding.owner_domain != request.domain.domain_id
        if foreign and (
            capability is None or capability.capability_id not in request.domain.imports
        ):
            diagnostics.append(
                CompilationDiagnostic(
                    "dependency.undeclared_import",
                    f"operations.{request.operation_id}.dependencies.{requirement.parameter_name}",
                    "a foreign dependency must be consumed through an explicitly imported capability",
                )
            )
            continue
        if (
            foreign
            and binding.writes_authorities
            and capability is not None
            and capability.kind is not CapabilityKind.COMMAND
        ):
            diagnostics.append(
                CompilationDiagnostic(
                    "authority.foreign_write",
                    f"operations.{request.operation_id}.dependencies.{requirement.parameter_name}",
                    "a foreign write port requires an imported command capability",
                )
            )
            continue
        compiled.append(CompiledDependency(requirement, binding, capability))
    return tuple(compiled), tuple(diagnostics)


def adapter_cycles(bindings: tuple[AdapterBinding, ...]) -> tuple[tuple[str, ...], ...]:
    """Construction cycles among adapter bindings.

    Contracts already proven acyclic are not revisited, so a wide diamond-shaped
    binding graph costs one traversal rather than one per distinct path.
    """

    graph = {binding.contract: binding.requires for binding in bindings}
    cycles: set[tuple[str, ...]] = set()
    settled: set[type[object]] = set()

    def visit(contract: type[object], trail: tuple[type[object], ...]) -> None:
        if contract in trail:
            cycle = trail[trail.index(contract) :] + (contract,)
            cycles.add(tuple(f"{item.__module__}.{item.__qualname__}" for item in cycle))
            return
        if contract in settled or contract not in graph:
            return
        for dependency in graph[contract]:
            visit(dependency, trail + (contract,))
        settled.add(contract)

    for contract in graph:
        visit(contract, ())
    return tuple(sorted(cycles))
