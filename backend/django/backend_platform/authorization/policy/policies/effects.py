from __future__ import annotations

from enum import StrEnum


class AccessRuleEffect(StrEnum):
    ALLOW = "allow"
    ADVISORY = "advisory"
    DENY = "deny"


__all__ = ["AccessRuleEffect"]
