"""The decision type and trace every authorization posture produces.

The trace is deliberately explicit so every decision remains explainable and
auditable. Visibility and action are distinct postures sharing this model.

An action decision answers "may this happen"; a visibility decision answers the
same question and additionally narrows *which rows* the answer covers, which is
what `scope` carries. A denial is a denial in both.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from backend_platform.authorization.vocabulary import (
    ActingMode,
    AuthorizationOutcome,
    AuthorizationScopeKind,
    PolicyPosture,
)


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    kind: str
    value: str


@dataclass(frozen=True, slots=True)
class MatchedPathway:
    """One rule that fired and what it contributed to the decision."""

    key: str
    effect: str
    reason_codes: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    evidence: tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True, slots=True)
class VisibilityScope:
    """How far a visibility allowance reaches.

    The constraint tuple is deliberately opaque data rather than a query
    object: a scope that could execute would put fact loading back inside the
    evaluator.
    """

    kind: str
    constraints: tuple[tuple[str, str, str], ...] = ()
    owner_ids: tuple[str, ...] = ()
    assignee_ids: tuple[str, ...] = ()

    @classmethod
    def none(cls) -> VisibilityScope:
        return cls("none")

    @classmethod
    def all(cls) -> VisibilityScope:
        return cls("all")


@dataclass(frozen=True, slots=True)
class AuthorizationTrace:
    policy_id: str
    capability_id: str
    posture: PolicyPosture
    principal_id: str
    actor_id: str
    effective_subject_id: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    reason_codes: tuple[str, ...]
    resource_type: str | None = None
    resource_id: str | None = None
    acting_mode: ActingMode = ActingMode.SELF
    impersonation_session_id: str | None = None
    delegation_ids: tuple[str, ...] = ()
    grant_ids: tuple[str, ...] = ()
    grant_labels: tuple[str, ...] = ()
    decisive_grant_label: str | None = None
    override_capability_id: str | None = None
    override_reason: str | None = None
    override_evidence: tuple[str, ...] = ()
    assignment_ids: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    decisive_pathway: str | None = None
    matched_policy_rule: str | None = None
    matched_pathways: tuple[MatchedPathway, ...] = ()
    grant_origin: str | None = None
    authority_identity_id: str | None = None
    authority_scope_id: str | None = None
    evidence: tuple[EvidenceRef, ...] = ()
    policy_version: str | None = None
    detail_level: str = "full"


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    outcome: AuthorizationOutcome
    trace: AuthorizationTrace
    scope: VisibilityScope = field(default_factory=VisibilityScope.none)

    @property
    def allowed(self) -> bool:
        return self.outcome is AuthorizationOutcome.ALLOW


__all__ = [
    "AuthorizationDecision",
    "AuthorizationTrace",
    "EvidenceRef",
    "MatchedPathway",
    "VisibilityScope",
]
