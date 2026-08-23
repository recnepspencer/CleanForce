from enum import StrEnum


class ResourceKey(StrEnum):
    """Base type for typed resource identifiers."""


class AppSlug(StrEnum):
    """Base type for typed app slugs."""


class OperationKey(StrEnum):
    """Base type for typed operation identifiers."""


class RelationshipKind(StrEnum):
    """Base type for typed relationship identifiers."""


class OriginKind(StrEnum):
    """Base type for typed provenance identifiers."""


class ResourceKind(StrEnum):
    """Base type for typed resource kind identifiers."""


__all__ = [
    "AppSlug",
    "OperationKey",
    "OriginKind",
    "RelationshipKind",
    "ResourceKey",
    "ResourceKind",
]
