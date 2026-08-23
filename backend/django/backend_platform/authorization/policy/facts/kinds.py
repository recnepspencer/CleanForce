from __future__ import annotations

from enum import StrEnum


class AccessFactKind(StrEnum):
    AUTHORITY = "authority"
    RELATIONSHIPS = "relationships"
    HISTORY = "history"
    APPLICATION = "application"
    COLLECTION_SCOPE = "collection_scope"


__all__ = ["AccessFactKind"]
