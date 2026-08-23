from __future__ import annotations

from enum import StrEnum

from backend_platform.contracts import StrictContract


class AccessSubjectField(StrEnum):
    PRINCIPAL_ID = "principal_id"
    ACTOR_ID = "actor_id"
    EFFECTIVE_SUBJECT_ID = "effective_subject_id"
    AUTHORITY_IDENTITY_ID = "authority_identity_id"
    AUTHORITY_SCOPE_ID = "authority_scope_id"


class AccessSubjectSetNodeKind(StrEnum):
    SUBJECT = "subject"
    RELATION = "relation"
    UNION = "union"
    INTERSECTION = "intersection"


class AccessSubjectRef(StrictContract):
    field: AccessSubjectField
    value: str


class AccessRelationRef(StrictContract):
    relation: str
    resource_namespace: str
    resource_id: str


class AccessResolvedSubjectSetNode(StrictContract):
    kind: AccessSubjectSetNodeKind
    subjects: tuple[AccessSubjectRef, ...] = ()
    relations: tuple[AccessRelationRef, ...] = ()
    children: tuple[AccessResolvedSubjectSetNode, ...] = ()


class AccessResolvedSubjectSet(StrictContract):
    root: AccessResolvedSubjectSetNode
    reason_codes: tuple[str, ...] = ()
    guard_codes: tuple[str, ...] = ()
    assignment_ids_considered: tuple[str, ...] = ()
    candidate_grants_considered: tuple[str, ...] = ()
    evidence_keys: tuple[str, ...] = ()


__all__ = [
    "AccessRelationRef",
    "AccessResolvedSubjectSet",
    "AccessResolvedSubjectSetNode",
    "AccessSubjectField",
    "AccessSubjectRef",
    "AccessSubjectSetNodeKind",
]
