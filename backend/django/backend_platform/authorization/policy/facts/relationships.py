from __future__ import annotations

from backend_platform.authorization.policy.facts.evidence import AccessEvidenceRecord
from backend_platform.contracts import StrictContract


class RelationshipFacts(StrictContract):
    truth_keys: tuple[str, ...] = ()
    evidence: tuple[AccessEvidenceRecord, ...] = ()

    def has(self, key: str) -> bool:
        return key in self.truth_keys


__all__ = ["RelationshipFacts"]
