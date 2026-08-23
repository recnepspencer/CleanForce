"""One authorization plan: the capability declaration and the policy, together.

The migration's first sentence is "lower current capability and scope
declarations into one authorization plan." Before this, a capability was an
`AuthorizationCapabilityDefinition` living in a separate registry — semantic
action, scope kinds, guard kinds and audit category — while the plan referred to
it by a free string, and scope existed only as an untyped field a fact loader
filled in. Three places had to agree, nothing checked that they did, and the
question "what is this policy defined over?" had no single answer.

The capability declaration is now part of the plan. `capability_id` still names
the capability, because two plans may govern one capability from different
postures, and `compiler` refuses two plans that declare the same capability
differently — a divided declaration is the failure this consolidation exists to
make impossible.

The port capability in `application.definitions` is a different idea sharing the
word: it is the unit of cross-domain dependency import, matched by contract
type. Nothing here refers to it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from backend_platform.authorization.decisions import AuthorizationDecision
from backend_platform.authorization.facts import AuthorizationFactLoader, AuthorizationFacts
from backend_platform.authorization.vocabulary import (
    AuditCategory,
    AuthorizationScopeKind,
    PolicyPosture,
)

AuthorizationEvaluator = Callable[[AuthorizationFacts], AuthorizationDecision]


@dataclass(frozen=True, slots=True)
class AuthorizationDenial:
    """The public failure earned when a valid identity lacks this capability."""

    detail: str = "Operation is not permitted."
    code: str = "authorization_denied"
    status: int = 403


@dataclass(frozen=True, slots=True)
class AuthorizationPlanDefinition:
    policy_id: str
    owner_domain: str
    capability_id: str
    fact_loader_contract: type[AuthorizationFactLoader]
    evaluator: AuthorizationEvaluator
    scope_kinds: tuple[AuthorizationScopeKind, ...]
    semantic_action: str
    audit_category: AuditCategory
    posture: PolicyPosture = PolicyPosture.ACTION
    guard_kinds: tuple[str, ...] = ()
    origin_assignment_kinds: tuple[str, ...] = ()
    denial: AuthorizationDenial = AuthorizationDenial()

    def capability_declaration(self) -> tuple[object, ...]:
        """The lowered capability, as the compiler compares it across plans.

        Posture is excluded on purpose: an action plan and a visibility plan
        over one capability are the two postures the locked decision keeps
        distinct, and they must be allowed to coexist. Everything else is a
        property of the capability itself and cannot differ between them.
        """

        return (
            self.capability_id,
            self.semantic_action,
            self.audit_category.value,
            tuple(sorted(self.scope_kinds)),
            tuple(sorted(self.guard_kinds)),
            tuple(sorted(self.origin_assignment_kinds)),
        )


@dataclass(frozen=True, slots=True)
class CompiledAuthorizationPlan:
    definition: AuthorizationPlanDefinition
    fact_loader: AuthorizationFactLoader


__all__ = [
    "AuthorizationEvaluator",
    "AuthorizationDenial",
    "AuthorizationPlanDefinition",
    "CompiledAuthorizationPlan",
]
