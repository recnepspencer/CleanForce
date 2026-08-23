from __future__ import annotations

from backend_platform.application.compiled import (
    CompiledApplicationTopology,
    CompiledDomain,
    CompiledFeature,
)
from backend_platform.application.definitions import (
    ApplicationDefinition,
    DomainDefinition,
)
from backend_platform.application.semantics import (
    ProviderDeclaration,
    ProviderSemanticConfigurationInvalid,
    ProviderSemanticConfigurationMissing,
    provider_semantic_identity,
)
from backend_platform.compiler.callable_identity import callable_identity_error
from backend_platform.compiler.invariants import validate_invariants
from backend_platform.compiler.topology_features import validate_features as _validate_features
from backend_platform.compiler.topology_validation import (
    append_cycles as _append_cycles,
)
from backend_platform.compiler.topology_validation import (
    claim_map as _claim_map,
)
from backend_platform.compiler.topology_validation import (
    contract_name,
)
from backend_platform.compiler.topology_validation import (
    diagnostic as _diagnostic,
)
from backend_platform.compiler.topology_validation import (
    merged_graph as _merged_graph,
)
from backend_platform.compiler.topology_validation import (
    repeated_contracts as _repeated,
)
from backend_platform.compiler.topology_validation import (
    report_disputes as _report_disputes,
)
from backend_platform.compiler.topology_validation import (
    require_unique as _require_unique,
)
from backend_platform.dependencies.compiler import adapter_cycles
from backend_platform.diagnostics import (
    ApplicationCompilationError,
    CompilationDiagnostic,
    fail_if_diagnostics,
)


def compile_application_topology(
    definition: ApplicationDefinition,
) -> CompiledApplicationTopology:
    diagnostics: list[CompilationDiagnostic] = []
    domains = {domain.domain_id: domain for domain in definition.domains}
    _require_unique("domain", [domain.domain_id for domain in definition.domains], diagnostics)
    selected = tuple(
        domains[domain_id] for domain_id in definition.deployment.domain_ids if domain_id in domains
    )
    for domain_id in definition.deployment.domain_ids:
        if domain_id not in domains:
            diagnostics.append(
                _diagnostic("deployment.unknown_domain", domain_id, "domain is not defined")
            )
    for domain_id in sorted(set(domains) - set(definition.deployment.domain_ids)):
        diagnostics.append(
            _diagnostic(
                "domain.not_deployed",
                domain_id,
                "domain is declared but no deployment profile selects it",
            )
        )
    _validate_ownership(selected, diagnostics)
    _validate_capability_graph(selected, diagnostics)
    _validate_projection_graph(selected, diagnostics)
    _validate_features(selected, definition, diagnostics)
    _validate_bindings(selected, definition, diagnostics)
    _require_unique("transport", list(definition.deployment.transports), diagnostics)
    for cycle in adapter_cycles(definition.deployment.adapter_bindings):
        diagnostics.append(
            _diagnostic(
                "dependency.construction_cycle",
                " -> ".join(cycle),
                "adapter construction is cyclic",
            )
        )
    fail_if_diagnostics(diagnostics)
    decisions = {item.feature_id: item.enabled for item in definition.deployment.feature_decisions}
    compiled_domains = tuple(
        CompiledDomain(
            definition=domain,
            authorities=domain.authorities,
            capabilities=domain.capabilities,
            projections=domain.projections,
            invariants=domain.invariants,
            features=tuple(
                CompiledFeature(feature, decisions.get(feature.feature_id, feature.default_enabled))
                for feature in domain.features
            ),
            authorization_plans=domain.authorization_plans,
        )
        for domain in selected
    )
    return CompiledApplicationTopology(
        application_id=definition.application_id,
        profile_id=definition.deployment.profile_id,
        domains=compiled_domains,
        adapter_bindings=definition.deployment.adapter_bindings,
        transports=tuple(sorted(definition.deployment.transports)),
    )


def _validate_ownership(
    domains: tuple[DomainDefinition, ...],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    authority_claims = _claim_map(
        domains, lambda item: [entry.authority_id for entry in item.authorities]
    )
    invariant_claims = _claim_map(
        domains, lambda item: [entry.invariant_id for entry in item.invariants]
    )
    _report_disputes("authority.disputed", authority_claims, diagnostics)
    _report_disputes("invariant.disputed", invariant_claims, diagnostics)
    operation_ids: list[str] = []
    authorization_ids: list[str] = []
    capability_ids: list[str] = []
    projection_ids: list[str] = []
    for domain in domains:
        for authority in domain.authorities:
            if authority.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic(
                        "authority.owner_mismatch", authority.authority_id, domain.domain_id
                    )
                )
        for capability in domain.capabilities:
            capability_ids.append(capability.capability_id)
            if capability.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic(
                        "capability.owner_mismatch", capability.capability_id, domain.domain_id
                    )
                )
        for operation in domain.operations:
            operation_ids.append(operation.operation_id)
            if error := callable_identity_error(operation.handler):
                diagnostics.append(
                    _diagnostic(
                        "operation.semantic_identity_invalid", operation.operation_id, error
                    )
                )
            if operation.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic(
                        "operation.orphan",
                        operation.operation_id,
                        "operation owner does not match its collection",
                    )
                )
        for plan in domain.authorization_plans:
            authorization_ids.append(plan.policy_id)
            if error := callable_identity_error(plan.evaluator):
                diagnostics.append(
                    _diagnostic("authorization.semantic_identity_invalid", plan.policy_id, error)
                )
            if plan.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic("authorization.owner_mismatch", plan.policy_id, domain.domain_id)
                )
        for projection in domain.projections:
            projection_ids.append(projection.projection_id)
            if projection.owner_domain != domain.domain_id:
                diagnostics.append(
                    _diagnostic(
                        "projection.owner_mismatch", projection.projection_id, domain.domain_id
                    )
                )
            if not projection.rebuildable:
                diagnostics.append(
                    _diagnostic(
                        "projection.not_rebuildable",
                        projection.projection_id,
                        "registered projections must be reconstructible",
                    )
                )
    validate_invariants(domains, authority_claims, diagnostics)
    _require_unique("operation", operation_ids, diagnostics)
    _require_unique("authorization", authorization_ids, diagnostics)
    _require_unique("capability", capability_ids, diagnostics)
    _require_unique("projection", projection_ids, diagnostics)


def _validate_capability_graph(
    domains: tuple[DomainDefinition, ...],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    owners = _claim_map(domains, lambda item: [entry.capability_id for entry in item.capabilities])
    graph = _merged_graph(
        (capability.capability_id, capability.dependencies)
        for domain in domains
        for capability in domain.capabilities
    )
    for domain in domains:
        for capability_id in domain.imports:
            if capability_id not in owners:
                diagnostics.append(
                    _diagnostic("import.unknown_capability", domain.domain_id, capability_id)
                )
            elif domain.domain_id in owners[capability_id]:
                diagnostics.append(
                    _diagnostic("import.local_capability", domain.domain_id, capability_id)
                )
        for capability in domain.capabilities:
            for dependency_id in capability.dependencies:
                if dependency_id not in owners:
                    diagnostics.append(
                        _diagnostic(
                            "capability.unknown_dependency", capability.capability_id, dependency_id
                        )
                    )
                elif (
                    domain.domain_id not in owners[dependency_id]
                    and dependency_id not in domain.imports
                ):
                    diagnostics.append(
                        _diagnostic(
                            "capability.undeclared_import", capability.capability_id, dependency_id
                        )
                    )
    _append_cycles("capability.dependency_cycle", graph, diagnostics)


def _validate_projection_graph(
    domains: tuple[DomainDefinition, ...],
    diagnostics: list[CompilationDiagnostic],
) -> None:
    authorities = {authority.authority_id for domain in domains for authority in domain.authorities}
    declarations = tuple(projection for domain in domains for projection in domain.projections)
    projections = {projection.projection_id for projection in declarations}
    graph = _merged_graph(
        (
            projection.projection_id,
            tuple(source for source in projection.sources if source in projections),
        )
        for projection in declarations
    )
    for projection in declarations:
        if projection.projection_id in authorities:
            diagnostics.append(
                _diagnostic(
                    "projection.authority_conflict",
                    projection.projection_id,
                    "a registered projection cannot also be a write authority",
                )
            )
        for source in projection.sources:
            if source not in authorities and source not in projections:
                diagnostics.append(
                    _diagnostic("projection.unknown_source", projection.projection_id, source)
                )
        if not projection.sources:
            diagnostics.append(
                _diagnostic(
                    "projection.source_missing", projection.projection_id, "source is required"
                )
            )
        if not projection.consistency or not projection.compatibility_id:
            diagnostics.append(
                _diagnostic(
                    "projection.contract_incomplete",
                    projection.projection_id,
                    "consistency and compatibility identity are required",
                )
            )
    _append_cycles("projection.derivation_cycle", graph, diagnostics)


def _validate_bindings(
    domains: tuple[DomainDefinition, ...],
    definition: ApplicationDefinition,
    diagnostics: list[CompilationDiagnostic],
) -> None:
    authority_claims = _claim_map(
        domains, lambda item: [entry.authority_id for entry in item.authorities]
    )
    invariant_claims = _claim_map(
        domains, lambda item: [entry.invariant_id for entry in item.invariants]
    )
    contracts = [binding.contract for binding in definition.deployment.adapter_bindings]
    _require_unique(
        "adapter_binding", [contract_name(item) for item in _repeated(contracts)], diagnostics
    )
    binding_contracts = set(contracts)
    for domain in domains:
        for capability in domain.capabilities:
            if capability.contract not in binding_contracts:
                diagnostics.append(
                    _diagnostic(
                        "capability.binding_missing",
                        capability.capability_id,
                        contract_name(capability.contract),
                    )
                )
    for binding in definition.deployment.adapter_bindings:
        if not isinstance(binding.provider, ProviderDeclaration):
            try:
                provider_semantic_identity(binding.provider)
            except (
                ProviderSemanticConfigurationMissing,
                ProviderSemanticConfigurationInvalid,
            ) as error:
                diagnostics.append(
                    _diagnostic(
                        "adapter.semantic_identity_invalid",
                        contract_name(binding.contract),
                        str(error),
                    )
                )
        for required_contract in binding.requires:
            if required_contract not in binding_contracts:
                diagnostics.append(
                    _diagnostic(
                        "dependency.binding_missing",
                        contract_name(binding.contract),
                        contract_name(required_contract),
                    )
                )
        for authority_id in binding.writes_authorities:
            if binding.owner_domain not in authority_claims.get(authority_id, ()):
                diagnostics.append(
                    _diagnostic(
                        "authority.foreign_binding", contract_name(binding.contract), authority_id
                    )
                )
        for invariant_id in binding.proves_invariants:
            if binding.owner_domain not in invariant_claims.get(invariant_id, ()):
                diagnostics.append(
                    _diagnostic(
                        "invariant.invalid_proof_binding",
                        contract_name(binding.contract),
                        invariant_id,
                    )
                )


__all__ = ["ApplicationCompilationError", "compile_application_topology"]
