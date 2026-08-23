from __future__ import annotations

from typing import Protocol

from backend_platform.contracts import StrictContract


class AccessGraphSubjectRef(StrictContract):
    namespace: str
    object_id: str
    relation: str | None = None


class AccessGraphObjectRef(StrictContract):
    namespace: str
    object_id: str


class AccessGraphCheckResult(StrictContract):
    allowed: bool
    evidence: tuple[str, ...] = ()


class AccessGraphAdapter(Protocol):
    def check_subject_relation(
        self,
        *,
        subject: AccessGraphSubjectRef,
        relation: str,
        resource: AccessGraphObjectRef,
    ) -> AccessGraphCheckResult: ...

    def expand_subject_set(
        self,
        *,
        relation: str,
        resource: AccessGraphObjectRef,
    ) -> tuple[AccessGraphSubjectRef, ...]: ...

    def list_objects_for_subject(
        self,
        *,
        subject: AccessGraphSubjectRef,
        relation: str,
        resource_namespace: str,
    ) -> tuple[AccessGraphObjectRef, ...]: ...


class NullAccessGraphAdapter:
    def check_subject_relation(
        self,
        *,
        subject: AccessGraphSubjectRef,
        relation: str,
        resource: AccessGraphObjectRef,
    ) -> AccessGraphCheckResult:
        return AccessGraphCheckResult(allowed=False)

    def expand_subject_set(
        self,
        *,
        relation: str,
        resource: AccessGraphObjectRef,
    ) -> tuple[AccessGraphSubjectRef, ...]:
        return ()

    def list_objects_for_subject(
        self,
        *,
        subject: AccessGraphSubjectRef,
        relation: str,
        resource_namespace: str,
    ) -> tuple[AccessGraphObjectRef, ...]:
        return ()


access_graph_adapter: AccessGraphAdapter = NullAccessGraphAdapter()


__all__ = [
    "AccessGraphAdapter",
    "AccessGraphCheckResult",
    "AccessGraphObjectRef",
    "AccessGraphSubjectRef",
    "NullAccessGraphAdapter",
    "access_graph_adapter",
]
