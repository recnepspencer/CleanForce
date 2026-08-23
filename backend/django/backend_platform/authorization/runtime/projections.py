from __future__ import annotations

from django.http import HttpRequest

from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationResourceEnvelope,
    AuthorizationScopeKind,
)
from backend_platform.authorization.runtime.evaluator import evaluate_authorization_plan
from backend_platform.authorization.runtime.extensions import AuthorizationExtensionBundle
from backend_platform.authorization.runtime.guards import resolve_capability_guards
from backend_platform.authorization.runtime.identity import (
    PlatformIdentityContext,
    read_impersonation_session,
)
from backend_platform.authorization.runtime.plans import (
    AuthorizationActorContext,
    AuthorizationEvaluationPlan,
    AuthorizationEvaluationRequest,
    AuthorizationGuardEvaluation,
    AuthorizationResolvedGrant,
)
from backend_platform.contracts import ProjectionContract


class AuthorizationRelationshipProjection(ProjectionContract):
    subject_type: str
    subject_id: str
    relation: str
    object_type: str
    object_id: str
    authority_scope_id: str | None = None
    origin_assignment_id: str | None = None
    origin_kind: str | None = None
    metadata: dict[str, object] = {}


class AuthorizationGrantProjection(ProjectionContract):
    grant_id: str
    grant_label: str | None = None
    capability_key: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    origin_assignment_ids: tuple[str, ...] = ()
    origin_kinds: tuple[str, ...] = ()


class AuthorizationSubjectProjection(ProjectionContract):
    actor_context: AuthorizationActorContext
    extension_bundle: AuthorizationExtensionBundle = AuthorizationExtensionBundle()
    relationship_facts: tuple[AuthorizationRelationshipProjection, ...] = ()


def build_authorization_extension_bundle(
    request: HttpRequest | None = None,
) -> AuthorizationExtensionBundle:
    impersonation_session = read_impersonation_session(request) if request is not None else None
    return AuthorizationExtensionBundle(
        impersonation_session=impersonation_session,
        delegations=(),
    )


def build_identity_authorization_projection(
    identity: PlatformIdentityContext,
    *,
    request: HttpRequest | None = None,
    purpose_of_use: str | None = None,
) -> tuple[AuthorizationActorContext, AuthorizationExtensionBundle]:
    from backend_platform.authorization.runtime.context import build_actor_context_for_identity

    extension_bundle = build_authorization_extension_bundle(request)
    resolved_purpose = purpose_of_use or identity.purpose_of_use
    actor_context = build_actor_context_for_identity(
        identity,
        purpose_of_use=resolved_purpose,
        auth_strength=identity.auth_strength,
    )
    return actor_context, extension_bundle


def build_identity_authorization_subject_projection(
    identity: PlatformIdentityContext,
    *,
    request: HttpRequest | None = None,
    purpose_of_use: str | None = None,
    relationship_facts: tuple[AuthorizationRelationshipProjection, ...] = (),
) -> AuthorizationSubjectProjection:
    actor_context, extension_bundle = build_identity_authorization_projection(
        identity,
        request=request,
        purpose_of_use=purpose_of_use,
    )
    return AuthorizationSubjectProjection(
        actor_context=actor_context,
        extension_bundle=extension_bundle,
        relationship_facts=relationship_facts,
    )


def build_subject_authorization_projection(
    subject_id: str,
    *,
    authority_identity_id: str | None = None,
    authority_scope_id: str | None = None,
    principal_id: str | None = None,
    auth_strength: str | None = None,
    purpose_of_use: str | None = None,
) -> tuple[AuthorizationActorContext, AuthorizationExtensionBundle]:
    from backend_platform.authorization.runtime.context import build_self_actor_context

    actor_context = build_self_actor_context(
        subject_id,
        authority_identity_id=authority_identity_id,
        authority_scope_id=authority_scope_id,
        principal_id=principal_id,
        auth_strength=auth_strength,
        purpose_of_use=purpose_of_use,
    )
    return actor_context, AuthorizationExtensionBundle()


def build_subject_authorization_subject_projection(
    subject_id: str,
    *,
    authority_identity_id: str | None = None,
    authority_scope_id: str | None = None,
    principal_id: str | None = None,
    auth_strength: str | None = None,
    purpose_of_use: str | None = None,
    relationship_facts: tuple[AuthorizationRelationshipProjection, ...] = (),
) -> AuthorizationSubjectProjection:
    actor_context, extension_bundle = build_subject_authorization_projection(
        subject_id,
        authority_identity_id=authority_identity_id,
        authority_scope_id=authority_scope_id,
        principal_id=principal_id,
        auth_strength=auth_strength,
        purpose_of_use=purpose_of_use,
    )
    return AuthorizationSubjectProjection(
        actor_context=actor_context,
        extension_bundle=extension_bundle,
        relationship_facts=relationship_facts,
    )


def with_relationship_facts(
    subject: AuthorizationSubjectProjection,
    relationship_facts: tuple[AuthorizationRelationshipProjection, ...],
) -> AuthorizationSubjectProjection:
    return subject.model_copy(update={"relationship_facts": relationship_facts})


def lower_grant_projection(
    grant_projection: AuthorizationGrantProjection,
) -> AuthorizationResolvedGrant:
    return AuthorizationResolvedGrant(
        grant_id=grant_projection.grant_id,
        grant_label=grant_projection.grant_label,
        capability_key=grant_projection.capability_key,
        scope_kind=grant_projection.scope_kind,
        scope_id=grant_projection.scope_id,
        origin_assignment_ids=grant_projection.origin_assignment_ids,
        origin_kinds=grant_projection.origin_kinds,
    )


def build_projected_evaluation_plan(
    *,
    subject: AuthorizationSubjectProjection,
    resource: AuthorizationResourceEnvelope,
    capability_key: str,
    grant_projections: tuple[AuthorizationGrantProjection, ...] = (),
    guards: tuple[AuthorizationGuardEvaluation, ...] = (),
    policy_version: str | None = None,
    guard_context: dict[str, object] | None = None,
) -> AuthorizationEvaluationPlan:
    extension_bundle = subject.extension_bundle
    resolved_guards = guards + resolve_capability_guards(
        capability_key=capability_key,
        guard_context=guard_context,
    )
    return AuthorizationEvaluationPlan(
        request=AuthorizationEvaluationRequest(
            actor=subject.actor_context,
            capability_key=capability_key,
            resource=resource,
        ),
        matched_grants=tuple(lower_grant_projection(grant) for grant in grant_projections),
        guards=resolved_guards,
        delegation_records=extension_bundle.delegations,
        impersonation_session=extension_bundle.impersonation_session,
        policy_version=policy_version,
    )


def evaluate_projected_capability(
    *,
    subject: AuthorizationSubjectProjection,
    resource: AuthorizationResourceEnvelope,
    capability_key: str,
    grant_projections: tuple[AuthorizationGrantProjection, ...] = (),
    guards: tuple[AuthorizationGuardEvaluation, ...] = (),
    policy_version: str | None = None,
    guard_context: dict[str, object] | None = None,
) -> AuthorizationDecision:
    return evaluate_authorization_plan(
        build_projected_evaluation_plan(
            subject=subject,
            resource=resource,
            capability_key=capability_key,
            grant_projections=grant_projections,
            guards=guards,
            policy_version=policy_version,
            guard_context=guard_context,
        )
    )
