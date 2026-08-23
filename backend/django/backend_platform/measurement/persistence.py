from __future__ import annotations

import logging

from backend_platform.jobs import dispatch_job
from backend_platform.jobs.runtime import RuntimeQueuedJobRecord
from backend_platform.measurement.constants import MEASUREMENT_RECORD_OPERATION_JOB_NAME
from backend_platform.measurement.contracts import OperationMeasurement
from backend_platform.models import PlatformOperationMeasurementRecord
from backend_platform.persistence.decoding import decode_stored_contract


class RecordMeasurementJob:
    def __init__(self, measurement: OperationMeasurement) -> None:
        self.measurement = measurement

    @property
    def name(self) -> str:
        return MEASUREMENT_RECORD_OPERATION_JOB_NAME

    @property
    def payload(self) -> dict[str, object]:
        return self.measurement.model_dump(mode="json")

    @property
    def idempotency_key(self) -> str:
        return str(self.measurement.measurement_id)

    @property
    def metadata(self) -> dict[str, str]:
        return {
            "operation_key": self.measurement.operation_key,
            "outcome": self.measurement.outcome.value,
        }

    @property
    def max_attempts(self) -> int:
        return 5

    def run(self) -> None:
        persist_measurement(self.measurement)


def dispatch_measurement_persistence(measurement: OperationMeasurement) -> None:
    job = RecordMeasurementJob(measurement)
    try:
        dispatch_job(job)
    except Exception:
        logging.getLogger("backend_platform.measurement").exception(
            "Failed to dispatch measurement persistence job",
            extra={"operation_measurement": measurement.model_dump(mode="json")},
        )


def persist_measurement(measurement: OperationMeasurement) -> None:
    PlatformOperationMeasurementRecord.objects.update_or_create(
        id=measurement.measurement_id,
        defaults={
            "operation_key": measurement.operation_key,
            "recorded_at": measurement.recorded_at,
            "outcome": measurement.outcome.value,
            "failure_class": measurement.failure_class,
            "duration_ms": measurement.duration_ms,
            "counters": measurement.counters,
            "metadata": measurement.metadata,
        },
    )


def _record_measurement_from_job(job: RuntimeQueuedJobRecord) -> None:
    """Decode and persist one queued measurement for the platform provider."""

    measurement = decode_stored_contract(OperationMeasurement, job.payload)
    persist_measurement(measurement)
