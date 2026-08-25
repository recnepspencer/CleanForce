from __future__ import annotations

from dataclasses import dataclass, replace

from backend_platform.application.compiled import CompiledApplicationTopology
from backend_platform.application.definitions import (
    AdapterBinding,
    ApplicationDefinition,
    AuthorityDefinition,
    CapabilityDefinition,
    DeploymentProfile,
    DomainDefinition,
    DurableInvariantDefinition,
    FeatureDecision,
)
from backend_platform.application.identity_session import semantic_identity_session
from backend_platform.application.semantics import (
    ProviderDeclaration,
    provider_semantic_identity,
)
from backend_platform.authorization import (
    AuthorizationPlanDefinition,
    AuthorizationProof,
    CompiledAuthorizationPlan,
)
from backend_platform.authorization.compiler import (
    AuthorizationCompilationRequest,
    compile_authorization_plan,
)
from backend_platform.compiler.ambient import ambient_dependencies
from backend_platform.compiler.operation_validation import (
    diagnostic,
    validate_authorization_posture,
    validate_operation_contract,
    validate_write_safety,
)
from backend_platform.compiler.read_authorities import validate_read_authorities
from backend_platform.compiler.topology import compile_application_topology
from backend_platform.dependencies.compiler import (
    CompiledDependency,
    DependencyCompilationRequest,
    compile_dependencies,
    handler_dependencies,
)
from backend_platform.diagnostics import CompilationDiagnostic, fail_if_diagnostics
from backend_platform.operations.definitions import (
    ConcurrencyPosture,
    OperationDefinition,
)
from backend_platform.persistence.compiler import compile_execution_bindings
from backend_platform.persistence.contracts import CompiledExecutionBindings


@dataclass(frozen=True, slots=True)
class CompiledOperation:
    definition: OperationDefinition
    authorization: CompiledAuthorizationPlan
    dependencies: tuple[CompiledDependency, ...]
    execution: CompiledExecutionBindings
    concurrency_coordinates: tuple[str, ...] = ()


class CounterfeitCompiledApplication(ValueError):
    """Raised when compiled application material no longer matches its seal."""


@dataclass(frozen=True, slots=True)
class CompiledApplication:
    """A compiled deployment: its topology and every operation compiled against it.

    Its digest and attestation are compiler-issued. Consumers recompute the live
    semantic manifest before admitting the artifact.
    """

    topology: CompiledApplicationTopology
    operations: tuple[CompiledOperation, ...]
    compilation_digest: str = ""
    _attestation: str = ""

    def operation(self, operation_id: str) -> CompiledOperation:
        return next(
            item for item in self.operations if item.definition.operation_id == operation_id
        )

    def has_attestation(self, expected: str) -> bool:
        return self._attestation == expected


_APPLICATION_VERIFICATIONS: dict[
    int,
    tuple[CompiledApplication, str, CompiledApplication],
] = {}


@dataclass(frozen=True, slots=True)
class OperationCompilationEnvironment:
    domain: DomainDefinition
    bindings: tuple[AdapterBinding, ...]
    capabilities: tuple[CapabilityDefinition, ...]
    invariant_definitions: tuple[DurableInvariantDefinition, ...]
    authorization_plans: tuple[AuthorizationPlanDefinition, ...]
    authorities: tuple[AuthorityDefinition, ...]


def _compile_application(
    definition: ApplicationDefinition,
) -> CompiledApplication:
    _require_truthful_provider_descriptors(definition.deployment.adapter_bindings)
    topology = compile_application_topology(definition)
    diagnostics: list[CompilationDiagnostic] = []
    capabilities = tuple(item for domain in topology.domains for item in domain.capabilities)
    authorization_plans = tuple(
        item for domain in topology.domains for item in domain.authorization_plans
    )
    invariant_definitions = tuple(item for domain in topology.domains for item in domain.invariants)
    authorities = tuple(
        item for domain in topology.domains for item in domain.definition.authorities
    )
    compiled: list[CompiledOperation] = []
    for domain in topology.domains:
        for member in domain.definition.operations:
            operation, operation_diagnostics = _compile_operation(
                member,
                OperationCompilationEnvironment(
                    domain.definition,
                    topology.adapter_bindings,
                    capabilities,
                    invariant_definitions,
                    authorization_plans,
                    authorities,
                ),
            )
            diagnostics.extend(operation_diagnostics)
            if operation is not None:
                compiled.append(operation)
    fail_if_diagnostics(diagnostics)
    provisional = CompiledApplication(
        topology,
        tuple(sorted(compiled, key=lambda item: item.definition.operation_id)),
    )
    from backend_platform.compiler.identity import application_identity

    digest = application_identity(provisional)
    sealed = replace(
        provisional,
        compilation_digest=digest,
        _attestation=digest,
    )
    _APPLICATION_VERIFICATIONS[id(sealed)] = (sealed, digest, sealed)
    return sealed


def _require_truthful_provider_descriptors(
    bindings: tuple[AdapterBinding, ...],
) -> None:
    for binding in bindings:
        descriptor = binding.provider_identity
        if isinstance(binding.provider, ProviderDeclaration):
            if descriptor is None:
                raise CounterfeitCompiledApplication(
                    "declared provider is missing its semantic descriptor"
                )
            continue
        if descriptor is None:
            continue
        try:
            actual = provider_semantic_identity(binding.provider)
        except (TypeError, ValueError) as error:
            raise CounterfeitCompiledApplication(
                "runtime provider cannot prove its semantic descriptor"
            ) from error
        if actual != descriptor:
            raise CounterfeitCompiledApplication(
                "runtime provider does not match its claimed semantic descriptor"
            )


def compile_application(definition: ApplicationDefinition) -> CompiledApplication:
    with semantic_identity_session():
        return _compile_application(definition)


def bind_application_providers(
    declaration: CompiledApplication,
    bindings: tuple[AdapterBinding, ...],
) -> CompiledApplication:
    """Bind runtime mechanisms to the one framework-free compiled graph."""

    with semantic_identity_session():
        approved = require_compiled_application(declaration)
        expected = tuple(
            sorted(_binding_contract(item) for item in approved.topology.adapter_bindings)
        )
        supplied = tuple(sorted(_binding_contract(item) for item in bindings))
        if supplied != expected:
            raise CounterfeitCompiledApplication(
                "runtime provider bindings do not match the compiled declaration"
            )
        for binding in bindings:
            if (
                binding.provider_identity is None
                or provider_semantic_identity(binding.provider) != binding.provider_identity
            ):
                raise CounterfeitCompiledApplication(
                    "runtime provider does not match its compiled semantic descriptor"
                )
        source = _source_definition(approved)
        deployment = replace(source.deployment, adapter_bindings=bindings)
        return _compile_application(replace(source, deployment=deployment))


def _binding_contract(binding: AdapterBinding) -> tuple[object, ...]:
    return (
        f"{binding.contract.__module__}.{binding.contract.__qualname__}",
        binding.owner_domain,
        binding.writes_authorities,
        binding.proves_invariants,
        tuple(f"{item.__module__}.{item.__qualname__}" for item in binding.requires),
        tuple(item.value for item in binding.guarantees),
        binding.provider_identity,
    )


def verify_compiled_application(application: object) -> bool:
    try:
        require_compiled_application(application)
    except (CounterfeitCompiledApplication, ValueError, TypeError):
        return False
    return True


def require_compiled_application(application: object) -> CompiledApplication:
    if not isinstance(application, CompiledApplication):
        raise CounterfeitCompiledApplication("consumer requires a compiled application")
    from backend_platform.compiler.identity import application_identity

    live_digest = application_identity(application)
    cached = _APPLICATION_VERIFICATIONS.get(id(application))
    if (
        cached is not None
        and cached[0] is application
        and cached[1] == live_digest
        and live_digest == application.compilation_digest
        and application.has_attestation(live_digest)
    ):
        return cached[2]
    expected = _compile_application(_source_definition(application))
    if (
        live_digest != application.compilation_digest
        or not application.has_attestation(live_digest)
        or live_digest != application_identity(expected)
    ):
        raise CounterfeitCompiledApplication(
            "compiled application no longer matches an independent compilation"
        )
    _APPLICATION_VERIFICATIONS[id(application)] = (application, live_digest, expected)
    return expected


def _source_definition(application: CompiledApplication) -> ApplicationDefinition:
    domains = tuple(item.definition for item in application.topology.domains)
    decisions = tuple(
        FeatureDecision(item.definition.feature_id, item.enabled)
        for domain in application.topology.domains
        for item in domain.features
    )
    deployment = DeploymentProfile(
        profile_id=application.topology.profile_id,
        domain_ids=tuple(domain.domain_id for domain in domains),
        adapter_bindings=application.topology.adapter_bindings,
        feature_decisions=decisions,
        transports=application.topology.transports,
    )
    return ApplicationDefinition(application.topology.application_id, domains, deployment)


def _compile_operation(
    operation: OperationDefinition,
    environment: OperationCompilationEnvironment,
) -> tuple[CompiledOperation | None, tuple[CompilationDiagnostic, ...]]:
    diagnostics: list[CompilationDiagnostic] = []
    try:
        requirements = handler_dependencies(operation.handler, AuthorizationProof)
    except (TypeError, NameError) as exc:
        diagnostics.append(diagnostic("operation.invalid_handler", operation, str(exc)))
        requirements = ()
    dependencies, dependency_diagnostics = compile_dependencies(
        DependencyCompilationRequest(
            operation.operation_id,
            environment.domain,
            requirements,
            environment.bindings,
            environment.capabilities,
        )
    )
    diagnostics.extend(dependency_diagnostics)
    authorization, authorization_diagnostics = _compile_operation_authorization(
        operation,
        environment,
    )
    diagnostics.extend(authorization_diagnostics)
    execution, execution_diagnostics = compile_execution_bindings(operation, environment.bindings)
    diagnostics.extend(execution_diagnostics)
    diagnostics.extend(validate_operation_contract(operation))
    diagnostics.extend(
        validate_write_safety(
            operation,
            dependencies,
            environment.invariant_definitions,
        )
    )
    diagnostics.extend(validate_read_authorities(operation, environment.authorities))
    for violation in ambient_dependencies(operation.handler):
        diagnostics.append(diagnostic("operation.ambient_dependency", operation, violation))
    if diagnostics or authorization is None or execution is None:
        return None, tuple(diagnostics)
    return CompiledOperation(
        operation,
        authorization,
        dependencies,
        execution,
        _concurrency_coordinates(operation, environment.invariant_definitions),
    ), ()


def _compile_operation_authorization(
    operation: OperationDefinition,
    environment: OperationCompilationEnvironment,
) -> tuple[CompiledAuthorizationPlan | None, tuple[CompilationDiagnostic, ...]]:
    authorization, diagnostics = compile_authorization_plan(
        AuthorizationCompilationRequest(
            operation.operation_id,
            operation.owner_domain,
            operation.authorization_id,
        ),
        environment.authorization_plans,
        environment.bindings,
    )
    violations: list[CompilationDiagnostic] = list(diagnostics)
    if authorization is not None:
        violations.extend(validate_authorization_posture(operation, authorization.definition))
        for violation in ambient_dependencies(authorization.definition.evaluator):
            violations.append(
                diagnostic(
                    "authorization.ambient_evaluator",
                    operation,
                    violation,
                )
            )
    return authorization, tuple(violations)


def _concurrency_coordinates(
    operation: OperationDefinition,
    invariants: tuple[DurableInvariantDefinition, ...],
) -> tuple[str, ...]:
    posture = operation.write_safety
    if posture is None or posture.concurrency is ConcurrencyPosture.NONE:
        return ()
    application_coordinates = tuple(
        f"{item.authority_id}:{item.invariant_id}"
        for item in invariants
        if item.invariant_id in posture.affected_invariants and item.application_proof is not None
    )
    return application_coordinates or (f"operation:{operation.operation_id}",)


__all__ = [
    "CompiledApplication",
    "CompiledOperation",
    "CounterfeitCompiledApplication",
    "bind_application_providers",
    "compile_application",
    "require_compiled_application",
    "verify_compiled_application",
]
