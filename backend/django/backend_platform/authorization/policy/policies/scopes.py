from __future__ import annotations

from typing import Protocol

from backend_platform.authorization.policy.capabilities import AccessScopeKind
from backend_platform.authorization.policy.facts import AccessFactSnapshot
from backend_platform.authorization.policy.scope import CollectionScope
from backend_platform.contracts import StrictContract


class AccessScopeResolver(Protocol):
    key: str

    def resolve(self, facts: AccessFactSnapshot) -> CollectionScope: ...


class AccessNamedScopeResolver:
    def __init__(self, key: str) -> None:
        self.key = key

    def resolve(self, facts: AccessFactSnapshot) -> CollectionScope:
        return facts.collection_scope


class AccessStaticScopeResolver:
    def __init__(self, *, key: str, scope: CollectionScope) -> None:
        self.key = key
        self._scope = scope

    def resolve(self, facts: AccessFactSnapshot) -> CollectionScope:
        return self._scope


class AccessPolicyScopeLocator(StrictContract):
    scope_kind: AccessScopeKind
    locator: str


__all__ = [
    "AccessNamedScopeResolver",
    "AccessPolicyScopeLocator",
    "AccessScopeResolver",
    "AccessStaticScopeResolver",
]
