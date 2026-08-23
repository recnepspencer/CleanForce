from __future__ import annotations

from typing import Protocol

from backend_platform.authorization.policy.facts import AccessFactKind, AccessFactSnapshot
from backend_platform.authorization.policy.policies.conditions import AccessConditionEvaluation


class AccessRelationAdapter(Protocol):
    key: str
    required_fact_kinds: tuple[AccessFactKind, ...]

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation: ...


class RelationshipFactAdapter:
    def __init__(self, relation_key: str) -> None:
        self.key = f"relation:{relation_key}"
        self.required_fact_kinds = (AccessFactKind.RELATIONSHIPS,)
        self._relation_key = relation_key

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation:
        matched = facts.relationships.has(self._relation_key)
        evidence = tuple(
            evidence.value
            for evidence in facts.relationships.evidence
            if evidence.kind == self._relation_key
        )
        return AccessConditionEvaluation(
            matched=matched,
            reason_codes=(f"relationship.{self._relation_key}",) if matched else (),
            assignment_ids_considered=evidence if matched else (),
            evidence_keys=evidence if matched else (),
        )


__all__ = ["AccessRelationAdapter", "RelationshipFactAdapter"]
