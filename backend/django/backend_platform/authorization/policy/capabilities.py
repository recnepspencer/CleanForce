from __future__ import annotations

from backend_platform.authorization.runtime.contracts import (
    AuthorizationAuditCategory as AccessAuditCategory,
)
from backend_platform.authorization.runtime.contracts import (
    AuthorizationCapabilityDefinition as AccessCapabilityDefinition,
)

# One open scope-name contract, imported from the compiled platform's
# vocabulary. Applications supply the semantic values used by their policies.
from backend_platform.authorization.vocabulary import (
    AuthorizationScopeKind as AccessScopeKind,
)


def capability(
    *,
    key: str,
    semantic_action: str,
    scopes: tuple[AccessScopeKind, ...],
    audit_category: AccessAuditCategory,
    origin_assignment_kinds: tuple[str, ...] = (),
    guard_kinds: tuple[str, ...] = (),
) -> AccessCapabilityDefinition:
    return AccessCapabilityDefinition(
        key=key,
        semantic_action=semantic_action,
        scope_kinds=scopes,
        origin_assignment_kinds=origin_assignment_kinds,
        guard_kinds=guard_kinds,
        audit_category=audit_category,
    )


class AccessCapabilityRegistry:
    def __init__(self) -> None:
        self._definitions_by_key: dict[str, AccessCapabilityDefinition] = {}

    def register(self, definition: AccessCapabilityDefinition) -> None:
        from backend_platform.api.errors import PlatformDeclarationError

        existing = self._definitions_by_key.get(definition.key)
        if existing is not None and existing != definition:
            raise PlatformDeclarationError(
                f"Capability '{definition.key}' is already registered.",
                code="duplicate_access_capability",
                detail={"capability_key": definition.key},
            )
        self._definitions_by_key[definition.key] = definition

    def register_many(self, *definitions: AccessCapabilityDefinition) -> None:
        for definition in definitions:
            self.register(definition)

    def contains(self, key: str) -> bool:
        return key in self._definitions_by_key

    def resolve(self, key: str) -> AccessCapabilityDefinition:
        from backend_platform.api.errors import PlatformDeclarationError

        try:
            return self._definitions_by_key[key]
        except KeyError as exc:
            raise PlatformDeclarationError(
                f"Capability '{key}' is not registered.",
                code="unknown_access_capability",
                detail={"capability_key": key},
            ) from exc

    def all(self) -> tuple[AccessCapabilityDefinition, ...]:
        return tuple(
            self._definitions_by_key[key] for key in sorted(self._definitions_by_key.keys())
        )

    def clear(self) -> None:
        self._definitions_by_key.clear()


capability_registry = AccessCapabilityRegistry()


def install_access_capabilities(registry: AccessCapabilityRegistry) -> None:
    """Install the capabilities owned by the platform itself."""

    registry.register(
        AccessCapabilityDefinition(
            key="platform.identity.impersonate",
            semantic_action="impersonate_identity",
            scope_kinds=("identity",),
            audit_category=AccessAuditCategory.GOVERNANCE,
        )
    )


__all__ = [
    "AccessAuditCategory",
    "AccessCapabilityDefinition",
    "AccessCapabilityRegistry",
    "AccessScopeKind",
    "capability",
    "capability_registry",
    "install_access_capabilities",
]
