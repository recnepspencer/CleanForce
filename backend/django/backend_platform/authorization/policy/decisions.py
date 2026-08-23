from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from backend_platform.authorization.policy.capabilities import AccessScopeKind
from backend_platform.authorization.policy.scope import CollectionScope
from backend_platform.contracts import StrictContract


class AccessDecisionOutcome(StrEnum):
    ALLOW = "allow"
    ADVISORY = "advisory"
    DENY = "deny"


class AccessEvidenceRef(StrictContract):
    kind: str
    value: str


class AccessMatchedPathway(StrictContract):
    key: str
    effect: str
    reason_codes: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    evidence: tuple[AccessEvidenceRef, ...] = ()


class AccessDecisionTrace(StrictContract):
    capability_key: str
    principal_id: str | None = None
    actor_id: str | None = None
    effective_subject_id: str | None = None
    authority_identity_id: str | None = None
    authority_scope_id: str | None = None
    scope_kind: AccessScopeKind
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
    matched_pathways: tuple[AccessMatchedPathway, ...] = ()
    evidence: tuple[AccessEvidenceRef, ...] = ()
    policy_version: str | None = None
    compiled_plan_key: str | None = None
    detail_level: str = "full"


class AccessActionDecision(StrictContract):
    capability_key: str
    outcome: AccessDecisionOutcome
    trace: AccessDecisionTrace | None = None


class VisibilityDecision(StrictContract):
    capability_key: str
    outcome: AccessDecisionOutcome
    scope: CollectionScope = Field(default_factory=CollectionScope.none)
    trace: AccessDecisionTrace | None = None
    advisory_reason_codes: tuple[str, ...] = ()


class FieldVisibilityDecision(StrictContract):
    capability_key: str
    outcome: AccessDecisionOutcome
    visible_fields: tuple[str, ...] = ()
    hidden_fields: tuple[str, ...] = ()
    trace: AccessDecisionTrace | None = None


__all__ = [
    "AccessActionDecision",
    "AccessDecisionOutcome",
    "AccessDecisionTrace",
    "AccessEvidenceRef",
    "AccessMatchedPathway",
    "FieldVisibilityDecision",
    "VisibilityDecision",
]
