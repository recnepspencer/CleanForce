from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field

from backend_platform.contracts import StrictContract

type MeasurementMetadataValue = str | int | float | bool | None


class OperationMeasurementOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class OperationMeasurement(StrictContract):
    measurement_id: UUID = Field(default_factory=uuid4)
    operation_key: str
    recorded_at: datetime
    outcome: OperationMeasurementOutcome
    duration_ms: float
    failure_class: str | None = None
    counters: dict[str, int] = Field(default_factory=dict)
    metadata: dict[str, MeasurementMetadataValue] = Field(default_factory=dict)
