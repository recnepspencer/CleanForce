from __future__ import annotations

from enum import StrEnum

from backend_platform.contracts import StrictContract


class CollectionScopeKind(StrEnum):
    NONE = "none"
    ALL = "all"
    OWNED = "owned"
    ASSIGNED = "assigned"
    CONSTRAINED = "constrained"


class ScopeConstraint(StrictContract):
    field_name: str
    operator: str = "eq"
    value: str


class CollectionScope(StrictContract):
    kind: CollectionScopeKind
    constraints: tuple[ScopeConstraint, ...] = ()
    owner_ids: tuple[str, ...] = ()
    assignee_ids: tuple[str, ...] = ()

    @classmethod
    def none(cls) -> CollectionScope:
        return cls(kind=CollectionScopeKind.NONE)

    @classmethod
    def all(cls) -> CollectionScope:
        return cls(kind=CollectionScopeKind.ALL)

    @classmethod
    def owned(cls, *owner_ids: str) -> CollectionScope:
        return cls(kind=CollectionScopeKind.OWNED, owner_ids=tuple(owner_ids))

    @classmethod
    def assigned(cls, *assignee_ids: str) -> CollectionScope:
        return cls(kind=CollectionScopeKind.ASSIGNED, assignee_ids=tuple(assignee_ids))

    @classmethod
    def constrained(cls, *constraints: ScopeConstraint) -> CollectionScope:
        return cls(kind=CollectionScopeKind.CONSTRAINED, constraints=tuple(constraints))


__all__ = [
    "CollectionScope",
    "CollectionScopeKind",
    "ScopeConstraint",
]
