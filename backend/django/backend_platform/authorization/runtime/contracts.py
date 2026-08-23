from __future__ import annotations

from enum import StrEnum

# Capability declarations and runtime projections share the vocabulary owned by
# the authorization package. Keeping that vocabulary below both layers prevents
# separate enums from silently drifting apart.
#
from backend_platform.authorization.vocabulary import (
    AuditCategory as AuthorizationAuditCategory,
)
from backend_platform.authorization.vocabulary import AuthorizationScopeKind
from backend_platform.contracts import ProjectionContract


class AuthorizationDecisionOutcome(StrEnum):
    ALLOW = "allow"
    ADVISORY = "advisory"
    DENY = "deny"


class AuthorizationCapabilityDefinition(ProjectionContract):
    key: str
    semantic_action: str
    scope_kinds: tuple[AuthorizationScopeKind, ...] = ()
    origin_assignment_kinds: tuple[str, ...] = ()
    guard_kinds: tuple[str, ...] = ()
    audit_category: AuthorizationAuditCategory


class AuthorizationResourceEnvelope(ProjectionContract):
    app_slug: str
    resource_type: str
    resource_id: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    authority_scope_id: str | None = None
    parent_scope_kind: AuthorizationScopeKind | None = None
    parent_scope_id: str | None = None
    owner_ids: tuple[str, ...] = ()


class AuthorizationDecisionTrace(ProjectionContract):
    capability_key: str
    principal_id: str | None = None
    actor_id: str | None = None
    effective_subject_id: str | None = None
    authority_identity_id: str | None = None
    authority_scope_id: str | None = None
    scope_kind: AuthorizationScopeKind
    scope_id: str
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    candidate_grant_labels_considered: tuple[str, ...] = ()
    guard_codes_applied: tuple[str, ...] = ()
    reason_codes: tuple[str, ...] = ()
    decisive_pathway: str | None = None
    matched_policy_rule: str | None = None
    grant_origin: str | None = None
    decisive_grant_label: str | None = None
    policy_version: str | None = None
    override_capability_key: str | None = None
    override_reason: str | None = None
    override_evidence: tuple[str, ...] = ()
    detail_level: str = "full"


class AuthorizationDecision(ProjectionContract):
    capability_key: str
    outcome: AuthorizationDecisionOutcome
    trace: AuthorizationDecisionTrace | None = None
