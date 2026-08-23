"""What an authorization decision is made *from*, and who is allowed to fetch it.

This is the loading half of the split the migration requires. A fact loader may
reach a database, a cache, or a remote service; it is a port, and the compiler
refuses to bind one that also writes an authority. Everything downstream of
`AuthorizationFacts` is pure, and `evaluators` enforces that mechanically by
importing this module and `decisions` and nothing that performs I/O.

`AuthorizationExtensions` carries only generic identity and authority
provenance. Application policy vocabulary belongs to the consumer-owned
`backend_platform.authorization.policy.AccessApplicationFact` contract rather than this
platform-wide execution model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from backend_platform.authorization.vocabulary import ActingMode, AuthorizationScopeKind


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    """Who is asking, on whose behalf, and under what correlation.

    `actor_id` is the human or service driving the request; `principal_id` is
    the identity it authenticated as; `effective_subject_id` is whose authority
    the decision is made against. Under `ActingMode.SELF` all three agree, and
    the three-way split is exactly what impersonation and delegation move.
    """

    principal_id: str
    actor_id: str
    effective_subject_id: str
    authority_identity_id: str
    authority_scope_id: str
    correlation_id: str
    acting_mode: ActingMode = ActingMode.SELF
    impersonation_session_id: str | None = None
    actor_email: str | None = None
    effective_subject_email: str | None = None
    delegated_capability_ids: tuple[str, ...] = ()
    authority_policy_id: str | None = None


@dataclass(frozen=True, slots=True)
class AuthorizationGrant:
    grant_id: str
    capability_id: str
    authority_identity_id: str
    authority_scope_id: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    origin: str
    label: str | None = None
    subject_id: str | None = None
    origin_assignment_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ImpersonationFact:
    """Authority-issued provenance for an impersonated execution context."""

    session_id: str
    principal_id: str
    actor_id: str
    effective_subject_id: str
    authority_scope_id: str


@dataclass(frozen=True, slots=True)
class DelegationFact:
    """One authority-issued link in a delegation chain."""

    delegation_id: str
    delegator_subject_id: str
    delegate_subject_id: str
    authority_scope_id: str
    capability_id: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    active: bool = True


@dataclass(frozen=True, slots=True)
class BreakGlass:
    """A deliberate, recorded override of a denial.

    The reason and evidence are required together. An override with no reason
    is indistinguishable from a bug that inverted an outcome, which is the
    property that makes break-glass auditable rather than merely permissive.
    """

    reason: str
    evidence: tuple[str, ...]
    capability_id: str

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("break-glass authorization requires a reason")
        if not self.evidence or any(not item.strip() for item in self.evidence):
            raise ValueError("break-glass authorization requires non-empty evidence")
        if not self.capability_id.strip():
            raise ValueError("break-glass authorization requires a capability")


@dataclass(frozen=True, slots=True)
class AuthorizationExtensions:
    acting_mode: ActingMode = ActingMode.SELF
    impersonation: ImpersonationFact | None = None
    delegations: tuple[DelegationFact, ...] = ()
    break_glass: BreakGlass | None = None


@dataclass(frozen=True, slots=True)
class AuthorizationFacts:
    context: ExecutionContext
    resource_type: str
    resource_id: str
    scope_kind: AuthorizationScopeKind
    scope_id: str
    authority_identity_id: str
    authority_scope_id: str
    grants: tuple[AuthorizationGrant, ...] = ()
    relationships: tuple[tuple[str, str], ...] = ()
    extensions: AuthorizationExtensions = field(default_factory=AuthorizationExtensions)


class AuthorizationFactLoader(Protocol):
    def load(self, value: object, context: ExecutionContext) -> AuthorizationFacts: ...


__all__ = [
    "AuthorizationExtensions",
    "AuthorizationFactLoader",
    "AuthorizationFacts",
    "AuthorizationGrant",
    "BreakGlass",
    "DelegationFact",
    "ExecutionContext",
    "ImpersonationFact",
]
