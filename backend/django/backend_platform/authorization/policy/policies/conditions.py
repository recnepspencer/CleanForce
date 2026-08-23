from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from backend_platform.authorization.policy.facts import AccessFactKind, AccessFactSnapshot
from backend_platform.authorization.policy.graph import (
    AccessGraphObjectRef,
    AccessGraphSubjectRef,
    access_graph_adapter,
)
from backend_platform.authorization.policy.policies.subjects import (
    AccessResolvedSubjectSet,
    AccessResolvedSubjectSetNode,
    AccessSubjectRef,
    AccessSubjectSetNodeKind,
)
from backend_platform.contracts import StrictContract


class AccessConditionEvaluation(StrictContract):
    matched: bool
    reason_codes: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    evidence_keys: tuple[str, ...] = ()


class AccessCondition(Protocol):
    key: str
    required_fact_kinds: tuple[AccessFactKind, ...]

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation: ...


class AccessOtherwiseCondition:
    key = "otherwise"
    required_fact_kinds: tuple[AccessFactKind, ...] = ()

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation:
        return AccessConditionEvaluation(matched=True)


class AccessPredicateCondition:
    def __init__(
        self,
        *,
        key: str,
        evaluator: Callable[[AccessFactSnapshot], bool],
        required_fact_kinds: tuple[AccessFactKind, ...] = (),
        reason_codes: tuple[str, ...] = (),
        guard_codes: tuple[str, ...] = (),
        assignment_ids_considered: tuple[str, ...] = (),
        candidate_grants_considered: tuple[str, ...] = (),
        evidence_keys: tuple[str, ...] = (),
    ) -> None:
        self.key = key
        self.required_fact_kinds = required_fact_kinds
        self._evaluator = evaluator
        self._reason_codes = reason_codes
        self._guard_codes = guard_codes
        self._assignment_ids_considered = assignment_ids_considered
        self._candidate_grants_considered = candidate_grants_considered
        self._evidence_keys = evidence_keys

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation:
        matched = self._evaluator(facts)
        return AccessConditionEvaluation(
            matched=matched,
            reason_codes=self._reason_codes if matched else (),
            guard_codes=self._guard_codes if matched else (),
            assignment_ids_considered=self._assignment_ids_considered if matched else (),
            candidate_grants_considered=self._candidate_grants_considered if matched else (),
            evidence_keys=self._evidence_keys if matched else (),
        )


class AccessSubjectSetResolver(Protocol):
    key: str
    required_fact_kinds: tuple[AccessFactKind, ...]

    def resolve(self, facts: AccessFactSnapshot) -> AccessResolvedSubjectSet: ...


class AccessSubjectSetCondition:
    def __init__(self, resolver: AccessSubjectSetResolver) -> None:
        self.key = resolver.key
        self.required_fact_kinds = resolver.required_fact_kinds
        self._resolver = resolver

    def evaluate(self, facts: AccessFactSnapshot) -> AccessConditionEvaluation:
        resolved = self._resolver.resolve(facts)
        matched = _subject_set_node_matches_actor(
            resolved.root,
            facts=facts,
            resource=AccessGraphObjectRef(
                namespace=facts.resource.resource_type,
                object_id=facts.resource.resource_id,
            ),
        )
        return AccessConditionEvaluation(
            matched=matched,
            reason_codes=resolved.reason_codes if matched else (),
            guard_codes=resolved.guard_codes if matched else (),
            assignment_ids_considered=resolved.assignment_ids_considered if matched else (),
            candidate_grants_considered=resolved.candidate_grants_considered if matched else (),
            evidence_keys=resolved.evidence_keys if matched else (),
        )


def _subject_matches_actor(subject: AccessSubjectRef, actor: object) -> bool:
    return str(getattr(actor, subject.field.value, "")) == subject.value


def _subject_set_node_matches_actor(
    node: AccessResolvedSubjectSetNode,
    *,
    facts: AccessFactSnapshot,
    resource: AccessGraphObjectRef,
) -> bool:
    actor = facts.actor
    if node.kind == AccessSubjectSetNodeKind.SUBJECT:
        return any(_subject_matches_actor(subject, actor) for subject in node.subjects)
    if node.kind == AccessSubjectSetNodeKind.UNION:
        return any(
            _subject_set_node_matches_actor(child, facts=facts, resource=resource)
            for child in node.children
        )
    if node.kind == AccessSubjectSetNodeKind.INTERSECTION:
        return all(
            _subject_set_node_matches_actor(child, facts=facts, resource=resource)
            for child in node.children
        )
    if node.kind == AccessSubjectSetNodeKind.RELATION:
        for relation in node.relations:
            result = access_graph_adapter.check_subject_relation(
                subject=AccessGraphSubjectRef(
                    namespace="identity",
                    object_id=actor.effective_subject_id,
                ),
                relation=relation.relation,
                resource=resource.model_copy(
                    update={
                        "namespace": relation.resource_namespace,
                        "object_id": relation.resource_id,
                    }
                ),
            )
            if result.allowed:
                return True
        return False
    return False


__all__ = [
    "AccessCondition",
    "AccessConditionEvaluation",
    "AccessOtherwiseCondition",
    "AccessPredicateCondition",
    "AccessSubjectSetCondition",
    "AccessSubjectSetResolver",
]
