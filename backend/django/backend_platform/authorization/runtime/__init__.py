from __future__ import annotations

from importlib import import_module

_EXPORTS: dict[str, tuple[str, str]] = {
    "AuthenticationRequiredError": (
        "backend_platform.authorization.runtime.errors",
        "AuthenticationRequiredError",
    ),
    "AuthorizationRailError": (
        "backend_platform.authorization.runtime.errors",
        "AuthorizationRailError",
    ),
    "InactiveIdentityError": (
        "backend_platform.authorization.runtime.errors",
        "InactiveIdentityError",
    ),
    "ApiKeyIdentity": ("backend_platform.authorization.runtime.identity", "ApiKeyIdentity"),
    "IdentityAuthority": ("backend_platform.authorization.runtime.identity", "IdentityAuthority"),
    "PlatformIdentityContext": (
        "backend_platform.authorization.runtime.identity",
        "PlatformIdentityContext",
    ),
    "configure_identity_authority": (
        "backend_platform.authorization.runtime.identity",
        "configure_identity_authority",
    ),
    "identity_is_present": (
        "backend_platform.authorization.runtime.identity",
        "identity_is_present",
    ),
    "read_impersonation_session": (
        "backend_platform.authorization.runtime.identity",
        "read_impersonation_session",
    ),
    "resolve_identity": ("backend_platform.authorization.runtime.identity", "resolve_identity"),
    "write_api_key_identity": (
        "backend_platform.authorization.runtime.identity",
        "write_api_key_identity",
    ),
    "read_recorded_boundary_decisions": (
        "backend_platform.authorization.runtime.facade",
        "read_recorded_boundary_decisions",
    ),
    "require_authenticated_identity": (
        "backend_platform.authorization.runtime.facade",
        "require_authenticated_identity",
    ),
    "require_authenticated_boundary": (
        "backend_platform.authorization.runtime.facade",
        "require_authenticated_boundary",
    ),
    "AuthorizationAuditCategory": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationAuditCategory",
    ),
    "AuthorizationCapabilityDefinition": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationCapabilityDefinition",
    ),
    "AuthorizationDecision": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationDecision",
    ),
    "AuthorizationDecisionOutcome": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationDecisionOutcome",
    ),
    "AuthorizationDecisionTrace": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationDecisionTrace",
    ),
    "AuthorizationResourceEnvelope": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationResourceEnvelope",
    ),
    "AuthorizationScopeKind": (
        "backend_platform.authorization.runtime.contracts",
        "AuthorizationScopeKind",
    ),
    "authorize": ("backend_platform.authorization.runtime.evaluator", "authorize"),
    "evaluate_authorization_boundary_plan": (
        "backend_platform.authorization.runtime.evaluator",
        "evaluate_authorization_boundary_plan",
    ),
    "evaluate_authorization_plan": (
        "backend_platform.authorization.runtime.evaluator",
        "evaluate_authorization_plan",
    ),
    "AuthorizationArtifactPolicy": (
        "backend_platform.authorization.runtime.boundary_plans",
        "AuthorizationArtifactPolicy",
    ),
    "AuthorizationBoundaryCheck": (
        "backend_platform.authorization.runtime.boundary_plans",
        "AuthorizationBoundaryCheck",
    ),
    "AuthorizationBoundaryDecision": (
        "backend_platform.authorization.runtime.boundary_plans",
        "AuthorizationBoundaryDecision",
    ),
    "AuthorizationBoundaryPlan": (
        "backend_platform.authorization.runtime.boundary_plans",
        "AuthorizationBoundaryPlan",
    ),
    "AuthorizationDecisionBundle": (
        "backend_platform.authorization.runtime.boundary_plans",
        "AuthorizationDecisionBundle",
    ),
    "decision_for_check_key": (
        "backend_platform.authorization.runtime.boundary_plans",
        "decision_for_check_key",
    ),
    "require_decision_for_check_key": (
        "backend_platform.authorization.runtime.boundary_plans",
        "require_decision_for_check_key",
    ),
    "require_allowed_decision": (
        "backend_platform.authorization.runtime.enforcement",
        "require_allowed_decision",
    ),
    "require_allowed_bundle_decision": (
        "backend_platform.authorization.runtime.enforcement",
        "require_allowed_bundle_decision",
    ),
    "build_actor_context_for_identity": (
        "backend_platform.authorization.runtime.context",
        "build_actor_context_for_identity",
    ),
    "build_self_actor_context": (
        "backend_platform.authorization.runtime.context",
        "build_self_actor_context",
    ),
    "current_authorization_scope_id": (
        "backend_platform.authorization.runtime.context",
        "current_authorization_scope_id",
    ),
    "AuthorizationBoundaryArtifact": (
        "backend_platform.authorization.runtime.boundaries",
        "AuthorizationBoundaryArtifact",
    ),
    "AuthorizationGrantProjection": (
        "backend_platform.authorization.runtime.projections",
        "AuthorizationGrantProjection",
    ),
    "AuthorizationRelationshipProjection": (
        "backend_platform.authorization.runtime.projections",
        "AuthorizationRelationshipProjection",
    ),
    "AuthorizationSubjectProjection": (
        "backend_platform.authorization.runtime.projections",
        "AuthorizationSubjectProjection",
    ),
    "build_authorization_extension_bundle": (
        "backend_platform.authorization.runtime.projections",
        "build_authorization_extension_bundle",
    ),
    "build_identity_authorization_projection": (
        "backend_platform.authorization.runtime.projections",
        "build_identity_authorization_projection",
    ),
    "build_identity_authorization_subject_projection": (
        "backend_platform.authorization.runtime.projections",
        "build_identity_authorization_subject_projection",
    ),
    "build_projected_evaluation_plan": (
        "backend_platform.authorization.runtime.projections",
        "build_projected_evaluation_plan",
    ),
    "build_subject_authorization_projection": (
        "backend_platform.authorization.runtime.projections",
        "build_subject_authorization_projection",
    ),
    "build_subject_authorization_subject_projection": (
        "backend_platform.authorization.runtime.projections",
        "build_subject_authorization_subject_projection",
    ),
    "evaluate_projected_capability": (
        "backend_platform.authorization.runtime.projections",
        "evaluate_projected_capability",
    ),
    "lower_grant_projection": (
        "backend_platform.authorization.runtime.projections",
        "lower_grant_projection",
    ),
    "with_relationship_facts": (
        "backend_platform.authorization.runtime.projections",
        "with_relationship_facts",
    ),
    "AUTHORIZATION_OBJECT_AUTHORITY_SCOPE": (
        "backend_platform.authorization.runtime.relationships",
        "AUTHORIZATION_OBJECT_AUTHORITY_SCOPE",
    ),
    "AUTHORIZATION_SUBJECT_AUTHORITY_IDENTITY": (
        "backend_platform.authorization.runtime.relationships",
        "AUTHORIZATION_SUBJECT_AUTHORITY_IDENTITY",
    ),
    "build_relationship_projection": (
        "backend_platform.authorization.runtime.relationships",
        "build_relationship_projection",
    ),
    "build_resource_link_relationship": (
        "backend_platform.authorization.runtime.relationships",
        "build_resource_link_relationship",
    ),
    "build_resource_membership_relationship": (
        "backend_platform.authorization.runtime.relationships",
        "build_resource_membership_relationship",
    ),
    "build_resource_owner_relationship": (
        "backend_platform.authorization.runtime.relationships",
        "build_resource_owner_relationship",
    ),
    "AuthorizationExtensionBundle": (
        "backend_platform.authorization.runtime.extensions",
        "AuthorizationExtensionBundle",
    ),
    "AuthorizationDelegationRecord": (
        "backend_platform.authorization.runtime.extensions",
        "AuthorizationDelegationRecord",
    ),
    "AuthorizationDelegationResolver": (
        "backend_platform.authorization.runtime.extensions",
        "AuthorizationDelegationResolver",
    ),
    "AuthorizationImpersonationResolver": (
        "backend_platform.authorization.runtime.extensions",
        "AuthorizationImpersonationResolver",
    ),
    "AuthorizationImpersonationSession": (
        "backend_platform.authorization.runtime.extensions",
        "AuthorizationImpersonationSession",
    ),
    "build_governance_decision": (
        "backend_platform.authorization.runtime.governance",
        "build_governance_decision",
    ),
    "resolve_capability_guards": (
        "backend_platform.authorization.runtime.guards",
        "resolve_capability_guards",
    ),
    "apply_override_decision": (
        "backend_platform.authorization.runtime.override",
        "apply_override_decision",
    ),
    "AuthorizationActingMode": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationActingMode",
    ),
    "AuthorizationActorContext": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationActorContext",
    ),
    "AuthorizationEvaluationPlan": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationEvaluationPlan",
    ),
    "AuthorizationEvaluationRequest": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationEvaluationRequest",
    ),
    "AuthorizationGuardEffect": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationGuardEffect",
    ),
    "AuthorizationGuardEvaluation": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationGuardEvaluation",
    ),
    "AuthorizationPlanResolver": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationPlanResolver",
    ),
    "AuthorizationResolvedGrant": (
        "backend_platform.authorization.runtime.plans",
        "AuthorizationResolvedGrant",
    ),
    "AUTHORIZATION_CAPABILITY_DEFINITIONS": (
        "backend_platform.authorization.runtime.vocabulary",
        "AUTHORIZATION_CAPABILITY_DEFINITIONS",
    ),
}

__all__ = tuple(_EXPORTS.keys())


def __getattr__(name: str):
    try:
        module_name, attribute_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(name) from exc
    module = import_module(module_name)
    value = getattr(module, attribute_name)
    globals()[name] = value
    return value
