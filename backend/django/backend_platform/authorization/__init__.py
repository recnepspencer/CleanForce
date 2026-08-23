"""One authorization model: one plan, one decision, and one trace.

Facts are loaded outside the pure evaluator; plans declare capabilities and
scopes together; decisions are immutable; and proofs are issued only after an
allowed execution has been admitted.
"""

from importlib import import_module

from backend_platform.authorization.decisions import (
    AuthorizationDecision,
    AuthorizationTrace,
    EvidenceRef,
    MatchedPathway,
    VisibilityScope,
)
from backend_platform.authorization.evaluators import (
    allow_from_matching_grant,
    narrowing_visibility,
    permitting_break_glass,
    through_delegation,
)
from backend_platform.authorization.fact_validation import AuthorizationFactViolation
from backend_platform.authorization.facts import (
    AuthorizationExtensions,
    AuthorizationFactLoader,
    AuthorizationFacts,
    AuthorizationGrant,
    BreakGlass,
    DelegationFact,
    ExecutionContext,
    ImpersonationFact,
)
from backend_platform.authorization.plans import (
    AuthorizationDenial,
    AuthorizationEvaluator,
    AuthorizationPlanDefinition,
    CompiledAuthorizationPlan,
)
from backend_platform.authorization.proof import (
    AuthorizationProof,
    CounterfeitAuthorizationProof,
)
from backend_platform.authorization.vocabulary import (
    ActingMode,
    AuditCategory,
    AuthorizationOutcome,
    AuthorizationScopeKind,
    PolicyPosture,
)

_LAZY_EXPORTS: dict[str, tuple[str, str]] = {
    "AccessActionDecision": (
        "backend_platform.authorization.policy",
        "AccessActionDecision",
    ),
    "AccessActorContext": ("backend_platform.authorization.policy", "AccessActorContext"),
    "AccessFactKind": ("backend_platform.authorization.policy", "AccessFactKind"),
    "AccessFactSet": ("backend_platform.authorization.policy", "AccessFactSet"),
    "AccessPolicy": ("backend_platform.authorization.policy", "AccessPolicy"),
    "AccessResourceEnvelope": (
        "backend_platform.authorization.policy",
        "AccessResourceEnvelope",
    ),
    "CollectionScope": ("backend_platform.authorization.policy", "CollectionScope"),
    "RelationshipFacts": ("backend_platform.authorization.policy", "RelationshipFacts"),
    "action": ("backend_platform.authorization.policy", "action"),
    "allow": ("backend_platform.authorization.policy", "allow"),
    "deny": ("backend_platform.authorization.policy", "deny"),
    "predicate": ("backend_platform.authorization.policy", "predicate"),
    "require_allowed_action": (
        "backend_platform.authorization.policy",
        "require_allowed_action",
    ),
    "resource": ("backend_platform.authorization.policy", "resource"),
    "AuthorizationCapabilityDecision": (
        "backend_platform.authorization.runtime",
        "AuthorizationDecision",
    ),
    "AuthorizationCapabilityGrant": (
        "backend_platform.authorization.runtime",
        "AuthorizationGrantProjection",
    ),
    "AuthorizationCapabilityResource": (
        "backend_platform.authorization.runtime",
        "AuthorizationResourceEnvelope",
    ),
    "AuthorizationImpersonationSession": (
        "backend_platform.authorization.runtime",
        "AuthorizationImpersonationSession",
    ),
    "IdentityAuthority": ("backend_platform.authorization.runtime", "IdentityAuthority"),
    "build_identity_authorization_subject_projection": (
        "backend_platform.authorization.runtime",
        "build_identity_authorization_subject_projection",
    ),
    "configure_identity_authority": (
        "backend_platform.authorization.runtime",
        "configure_identity_authority",
    ),
    "current_authorization_scope_id": (
        "backend_platform.authorization.runtime",
        "current_authorization_scope_id",
    ),
    "evaluate_projected_capability": (
        "backend_platform.authorization.runtime",
        "evaluate_projected_capability",
    ),
    "require_allowed_decision": (
        "backend_platform.authorization.runtime",
        "require_allowed_decision",
    ),
}

__all__ = [
    "ActingMode",
    "AuditCategory",
    "AuthorizationDecision",
    "AuthorizationDenial",
    "AuthorizationEvaluator",
    "AuthorizationExtensions",
    "AuthorizationFactViolation",
    "AuthorizationFactLoader",
    "AuthorizationFacts",
    "AuthorizationGrant",
    "AuthorizationOutcome",
    "AuthorizationPlanDefinition",
    "AuthorizationProof",
    "AuthorizationScopeKind",
    "AuthorizationTrace",
    "BreakGlass",
    "CompiledAuthorizationPlan",
    "CounterfeitAuthorizationProof",
    "DelegationFact",
    "EvidenceRef",
    "ExecutionContext",
    "ImpersonationFact",
    "MatchedPathway",
    "PolicyPosture",
    "VisibilityScope",
    "allow_from_matching_grant",
    "narrowing_visibility",
    "permitting_break_glass",
    "through_delegation",
    *_LAZY_EXPORTS,
]


def __getattr__(name: str):
    try:
        module_name, attribute_name = _LAZY_EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(name) from exc
    value = getattr(import_module(module_name), attribute_name)
    globals()[name] = value
    return value
