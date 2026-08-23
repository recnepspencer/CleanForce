from __future__ import annotations

from backend_platform.authorization.policy.facts.evidence import AccessEvidenceRecord
from backend_platform.contracts import StrictContract


class AuthorityFacts(StrictContract):
    authenticated: bool = False
    proof_keys: tuple[str, ...] = ()
    app_memberships: tuple[str, ...] = ()
    evidence: tuple[AccessEvidenceRecord, ...] = ()

    def has_proof(self, key: str) -> bool:
        return key in self.proof_keys

    def has_app_membership(self, slug: str) -> bool:
        return slug in self.app_memberships


__all__ = ["AuthorityFacts"]
