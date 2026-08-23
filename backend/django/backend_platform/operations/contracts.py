from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Generic, TypeVar
from uuid import UUID, uuid4

from django.utils import timezone

from backend_platform.audit.contracts import AuditMetadataValue
from backend_platform.measurement.contracts import MeasurementMetadataValue
from backend_platform.vocabulary import OperationKey, ResourceKey

PayloadT = TypeVar("PayloadT")


@dataclass(frozen=True, slots=True)
class OperationWarning:
    code: str
    detail: str


@dataclass(frozen=True, slots=True)
class OperationDecision:
    code: str
    detail: str


def _empty_audit_metadata() -> dict[str, AuditMetadataValue]:
    return {}


def _empty_measurement_metadata() -> dict[str, MeasurementMetadataValue]:
    return {}


def _empty_counters() -> dict[str, int]:
    return {}


@dataclass(frozen=True, slots=True)
class OperationResult(Generic[PayloadT]):
    resource_key: str | ResourceKey
    operation_key: str | OperationKey
    payload: PayloadT
    status_code: int = 200
    artifact_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=timezone.now)
    audit_event_key: str | None = None
    audit_metadata: dict[str, AuditMetadataValue] = field(default_factory=_empty_audit_metadata)
    measurement_metadata: dict[str, MeasurementMetadataValue] = field(
        default_factory=_empty_measurement_metadata
    )
    measurement_counters: dict[str, int] = field(default_factory=_empty_counters)
    warnings: tuple[OperationWarning, ...] = ()
    decisions: tuple[OperationDecision, ...] = ()


__all__ = [
    "OperationDecision",
    "OperationResult",
    "OperationWarning",
    "PayloadT",
]
