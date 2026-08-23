from __future__ import annotations

from importlib import import_module

_EXPORTS: dict[str, tuple[str, str]] = {
    "AccessActorContext": ("backend_platform.authorization.policy.actors", "AccessActorContext"),
    "AccessActingMode": ("backend_platform.authorization.policy.actors", "AccessActingMode"),
    "AccessAuditCategory": (
        "backend_platform.authorization.policy.capabilities",
        "AccessAuditCategory",
    ),
    "AccessCapabilityDefinition": (
        "backend_platform.authorization.policy.capabilities",
        "AccessCapabilityDefinition",
    ),
    "AccessCapabilityRegistry": (
        "backend_platform.authorization.policy.capabilities",
        "AccessCapabilityRegistry",
    ),
    "AccessScopeKind": ("backend_platform.authorization.policy.capabilities", "AccessScopeKind"),
    "AccessFactKind": ("backend_platform.authorization.policy.facts", "AccessFactKind"),
    "AccessApplicationFact": (
        "backend_platform.authorization.policy.facts",
        "AccessApplicationFact",
    ),
    "AccessFactSet": ("backend_platform.authorization.policy.facts", "AccessFactSet"),
    "RelationshipFacts": ("backend_platform.authorization.policy.facts", "RelationshipFacts"),
    "AccessPolicy": ("backend_platform.authorization.policy.policies", "AccessPolicy"),
    "action": ("backend_platform.authorization.policy.policies", "action"),
    "allow": ("backend_platform.authorization.policy.policies", "allow"),
    "deny": ("backend_platform.authorization.policy.policies", "deny"),
    "predicate": ("backend_platform.authorization.policy.policies", "predicate"),
    "resource": ("backend_platform.authorization.policy.policies", "resource"),
    "capability": ("backend_platform.authorization.policy.capabilities", "capability"),
    "capability_registry": (
        "backend_platform.authorization.policy.capabilities",
        "capability_registry",
    ),
    "AccessActionDecision": (
        "backend_platform.authorization.policy.decisions",
        "AccessActionDecision",
    ),
    "AccessDecisionOutcome": (
        "backend_platform.authorization.policy.decisions",
        "AccessDecisionOutcome",
    ),
    "AccessDecisionTrace": (
        "backend_platform.authorization.policy.decisions",
        "AccessDecisionTrace",
    ),
    "FieldVisibilityDecision": (
        "backend_platform.authorization.policy.decisions",
        "FieldVisibilityDecision",
    ),
    "VisibilityDecision": ("backend_platform.authorization.policy.decisions", "VisibilityDecision"),
    "require_allowed_action": (
        "backend_platform.authorization.policy.enforcement",
        "require_allowed_action",
    ),
    "require_visible_result": (
        "backend_platform.authorization.policy.enforcement",
        "require_visible_result",
    ),
    "ensure_access_runtime_registered": (
        "backend_platform.authorization.policy.bootstrap",
        "ensure_access_runtime_registered",
    ),
    "ensure_declared_access_policy_modules_loaded": (
        "backend_platform.authorization.policy.bootstrap",
        "ensure_declared_access_policy_modules_loaded",
    ),
    "ensure_global_access_capabilities_loaded": (
        "backend_platform.authorization.policy.bootstrap",
        "ensure_global_access_capabilities_loaded",
    ),
    "AccessResourceEnvelope": (
        "backend_platform.authorization.policy.resources",
        "AccessResourceEnvelope",
    ),
    "CollectionScope": ("backend_platform.authorization.policy.scope", "CollectionScope"),
    "CollectionScopeKind": ("backend_platform.authorization.policy.scope", "CollectionScopeKind"),
    "ScopeConstraint": ("backend_platform.authorization.policy.scope", "ScopeConstraint"),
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
