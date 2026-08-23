from __future__ import annotations

from backend_platform.authorization.policy.facts.evidence import AccessEvidenceRecord
from backend_platform.contracts import StrictContract


class AccessApplicationFact(StrictContract):
    """A consumer-owned authorization fact with platform-carried evidence."""

    key: str
    value: object
    evidence: tuple[AccessEvidenceRecord, ...] = ()


__all__ = ["AccessApplicationFact"]
