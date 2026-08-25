"""What makes two deployments the same application.

Two compilations of one definition are separate objects, so "this is the same
application" is a claim that has to be computed rather than asserted. This
module owns the comparison: every facet of the compiled topology that could
change behavior appears here, and anything omitted is a divergence nothing
downstream will notice.

It lives beside the compiler rather than in `backend_platform.testing` because
three unrelated callers need it and only one of them is test machinery: world
admission compares a test deployment with production, evidence reconciliation
decides which application a proof settles, and the HTTP compiler seals the
application a compiled API was built against. Leaving it in the testing package
made production transport code depend on the test package to answer a question
about production.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from backend_platform.application.definitions import AdapterBinding, CapabilityDefinition
from backend_platform.application.executable_semantics import annotation_identity
from backend_platform.application.identity_session import cached_object_identity
from backend_platform.application.semantics import (
    ProviderSemanticIdentity,
    provider_semantic_identity,
)
from backend_platform.compiler.callable_identity import callable_identity
from backend_platform.compiler.contract_identity import contract_identity
from backend_platform.compiler.manifest_encoding import manifest_json_value
from backend_platform.compiler.operations import CompiledApplication, CompiledOperation
from backend_platform.compiler.runtime_identity import runtime_authority_manifest
from backend_platform.operations import WriteSafetyPosture


@dataclass(frozen=True, slots=True)
class SemanticApplicationManifest:
    """Versioned, mechanically enumerable facets of deployment meaning."""

    format_version: int
    application_id: str
    profile_id: str
    transports: tuple[str, ...]
    domains: tuple[object, ...]
    authorities: tuple[object, ...]
    capabilities: tuple[object, ...]
    projections: tuple[object, ...]
    invariants: tuple[object, ...]
    features: tuple[object, ...]
    authorizations: tuple[object, ...]
    bindings: tuple[object, ...]
    operations: tuple[object, ...]
    runtime_authority: tuple[tuple[str, str], ...]


def semantic_application_manifest(application: CompiledApplication) -> SemanticApplicationManifest:
    topology = application.topology
    return SemanticApplicationManifest(
        format_version=topology.manifest_version,
        application_id=topology.application_id,
        profile_id=topology.profile_id,
        transports=topology.transports,
        domains=tuple(sorted(domain.definition.domain_id for domain in topology.domains)),
        authorities=_authority_manifest(application),
        capabilities=_capability_manifest(application),
        projections=_projection_manifest(application),
        invariants=_invariant_manifest(application),
        features=_feature_manifest(application),
        authorizations=_authorization_manifest(application),
        bindings=_binding_manifest(application),
        operations=_operation_manifest(application),
        runtime_authority=runtime_authority_manifest(),
    )


def application_digest(manifest: SemanticApplicationManifest) -> str:
    encoded = json.dumps(
        asdict(manifest),
        default=manifest_json_value,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def application_identity(application: CompiledApplication) -> str:
    """The digest of what this application means, for comparing two compilations.

    Obligation identities are built from operation ids, so two different
    applications that share an operation id owe obligations with the same name.
    Anything deciding whether a proof belongs to an application must compare
    this, not the name.

    The digest is deliberately recomputed at every external admission boundary.
    Frozen dataclasses prevent ordinary edits, but raw nested mutation is part
    of the platform threat model. Nested consumers inside one synchronous
    compiler operation may reuse the proof through ``semantic_identity_session``;
    that session is discarded before control returns, so a later admission sees
    current object state rather than inheriting an earlier assertion.

    """

    return cached_object_identity(
        "compiled_application",
        application,
        lambda: application_digest(semantic_application_manifest(application)),
    )


def _operation_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.definition.operation_id,
                item.definition.owner_domain,
                item.definition.kind.value,
                contract_identity(item.definition.input_contract),
                contract_identity(item.definition.output_contract),
                callable_identity(item.definition.handler),
                item.definition.authorization_id,
                item.definition.collection_scope.value,
                tuple(
                    (
                        problem.problem_id,
                        problem.status,
                        contract_identity(problem.contract),
                        problem.code,
                    )
                    for problem in item.definition.problems
                ),
                item.definition.audit_event,
                asdict(item.definition.audit_target) if item.definition.audit_target else None,
                item.definition.written_authorities,
                item.definition.read_authorities,
                _write_safety_manifest(item.definition.write_safety),
                item.definition.outbox_events,
                item.definition.measurements,
                item.definition.measurement_key,
                _compiled_authorization_manifest(application, item),
                _compiled_dependency_manifest(item),
                _compiled_execution_manifest(application, item),
                item.concurrency_coordinates,
            )
            for item in application.operations
        )
    )


def _authority_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.authority_id,
                item.owner_domain,
                asdict(item.semantic_contract) if item.semantic_contract else None,
            )
            for domain in application.topology.domains
            for item in domain.authorities
        )
    )


def _capability_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            _capability_definition_manifest(item)
            for domain in application.topology.domains
            for item in domain.capabilities
        )
    )


def _projection_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.projection_id,
                item.owner_domain,
                item.sources,
                item.consequence.value,
                item.consistency,
                item.rebuildable,
                item.compatibility_id,
            )
            for domain in application.topology.domains
            for item in domain.projections
        )
    )


def _invariant_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.invariant_id,
                item.owner_domain,
                item.authority_id,
                item.enforcement.value,
                (
                    (
                        item.constraint.table,
                        item.constraint.columns,
                        item.constraint.kind.value,
                        item.constraint.definition_sql,
                    )
                    if item.constraint
                    else None
                ),
                (
                    (
                        item.application_proof.mechanism.value,
                        item.application_proof.operation_ids,
                        item.application_proof.coordinate_key_field,
                        item.application_proof.rationale,
                        annotation_identity(item.application_proof.coordinate_contract),
                    )
                    if item.application_proof
                    else None
                ),
            )
            for domain in application.topology.domains
            for item in domain.invariants
        )
    )


def _feature_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.definition.feature_id,
                item.definition.owner_domain,
                item.definition.scope.value,
                item.enabled,
                item.definition.dependencies,
                item.definition.mutually_exclusive_with,
                item.definition.removal_gate,
            )
            for domain in application.topology.domains
            for item in domain.features
        )
    )


def _authorization_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(
            (
                item.policy_id,
                item.owner_domain,
                item.posture.value,
                item.capability_declaration(),
                contract_identity(item.fact_loader_contract),
                callable_identity(item.evaluator),
            )
            for domain in application.topology.domains
            for item in domain.authorization_plans
        )
    )


def _binding_manifest(application: CompiledApplication) -> tuple[object, ...]:
    return tuple(
        sorted(_adapter_binding_manifest(item) for item in application.topology.adapter_bindings)
    )


def _compiled_authorization_manifest(
    application: CompiledApplication,
    item: CompiledOperation,
) -> tuple[object, ...]:
    authorization = item.authorization
    definition = authorization.definition
    return (
        definition.policy_id,
        definition.owner_domain,
        definition.posture.value,
        definition.capability_declaration(),
        contract_identity(definition.fact_loader_contract),
        callable_identity(definition.evaluator),
        _provider_manifest(_provider_identity(application, authorization.fact_loader)),
    )


def _compiled_dependency_manifest(item: CompiledOperation) -> tuple[object, ...]:
    return tuple(
        (
            dependency.requirement.parameter_name,
            contract_identity(dependency.requirement.contract),
            _adapter_binding_manifest(dependency.binding),
            (
                _capability_definition_manifest(dependency.capability)
                if dependency.capability
                else None
            ),
        )
        for dependency in item.dependencies
    )


def _adapter_binding_manifest(binding: AdapterBinding) -> tuple[object, ...]:
    return (
        contract_identity(binding.contract),
        _provider_manifest(
            binding.provider_identity or provider_semantic_identity(binding.provider)
        ),
        binding.owner_domain,
        binding.writes_authorities,
        binding.proves_invariants,
        tuple(contract_identity(contract) for contract in binding.requires),
        tuple(guarantee.value for guarantee in binding.guarantees),
    )


def _capability_definition_manifest(capability: CapabilityDefinition) -> tuple[object, ...]:
    return (
        capability.capability_id,
        capability.owner_domain,
        contract_identity(capability.contract),
        capability.kind.value,
        capability.dependencies,
    )


def _compiled_execution_manifest(
    application: CompiledApplication,
    item: CompiledOperation,
) -> tuple[object, ...]:
    execution = item.execution
    return tuple(
        (name, _provider_manifest(_provider_identity(application, provider)) if provider else None)
        for name, provider in (
            ("transaction", execution.transaction),
            ("invariant_enforcer", execution.invariant_enforcer),
            ("idempotency", execution.idempotency),
            ("concurrency", execution.concurrency),
            ("audit", execution.audit),
            ("outbox", execution.outbox),
            ("measurement", execution.measurement),
        )
    )


def _provider_identity(
    application: CompiledApplication,
    provider: object,
) -> ProviderSemanticIdentity:
    for binding in application.topology.adapter_bindings:
        if binding.provider is provider:
            return binding.provider_identity or provider_semantic_identity(provider)
    return provider_semantic_identity(provider)


def _write_safety_manifest(posture: WriteSafetyPosture | None) -> object:
    if posture is None:
        return None
    idempotency = posture.idempotency
    return (
        posture.transaction.value,
        posture.retry.value,
        posture.concurrency.value,
        posture.affected_invariants,
        posture.concurrency_token_field,
        posture.concurrency_key_field,
        (
            contract_identity(idempotency.key_contract),
            contract_identity(idempotency.replay_contract),
            idempotency.key_field,
            idempotency.key_source.value,
        )
        if idempotency
        else None,
    )


def _provider_manifest(identity: ProviderSemanticIdentity) -> tuple[str, str, str]:
    return (
        identity.implementation,
        identity.implementation_digest,
        identity.configuration_digest,
    )


__all__ = [
    "SemanticApplicationManifest",
    "application_digest",
    "application_identity",
    "semantic_application_manifest",
]
