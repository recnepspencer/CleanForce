from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Generic, TypeVar
from uuid import UUID, uuid4

from django.utils import timezone

from backend_platform.audit.contracts import AuditMetadataValue
from backend_platform.measurement.contracts import MeasurementMetadataValue

PayloadT = TypeVar("PayloadT")


class CrudAction(StrEnum):
    LIST = "list"
    DETAIL = "detail"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    ASSIGN = "assign"
    REMOVE = "remove"
    INVITE = "invite"
    REVOKE = "revoke"


@dataclass(frozen=True)
class CrudSubjectRef:
    domain: str
    entity_type: str
    entity_id: str


def _empty_audit_metadata() -> dict[str, AuditMetadataValue]:
    return {}


def _empty_measurement_metadata() -> dict[str, MeasurementMetadataValue]:
    return {}


def _empty_counters() -> dict[str, int]:
    return {}


@dataclass(frozen=True)
class CrudReadArtifact(Generic[PayloadT]):
    resource_key: str
    action: CrudAction
    operation_key: str
    payload: PayloadT
    occurred_at: datetime = field(default_factory=timezone.now)
    artifact_id: UUID = field(default_factory=uuid4)
    subject: CrudSubjectRef | None = None
    workflow_key: str | None = None
    measurement_metadata: dict[str, MeasurementMetadataValue] = field(
        default_factory=_empty_measurement_metadata
    )
    measurement_counters: dict[str, int] = field(default_factory=_empty_counters)


@dataclass(frozen=True)
class CrudMutationArtifact(Generic[PayloadT]):
    resource_key: str
    action: CrudAction
    operation_key: str
    payload: PayloadT
    occurred_at: datetime = field(default_factory=timezone.now)
    artifact_id: UUID = field(default_factory=uuid4)
    subject: CrudSubjectRef | None = None
    workflow_key: str | None = None
    audit_event_key: str | None = None
    audit_metadata: dict[str, AuditMetadataValue] = field(default_factory=_empty_audit_metadata)
    measurement_metadata: dict[str, MeasurementMetadataValue] = field(
        default_factory=_empty_measurement_metadata
    )
    measurement_counters: dict[str, int] = field(default_factory=_empty_counters)
