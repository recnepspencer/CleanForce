from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from time import perf_counter

from backend_platform.measurement.contracts import (
    MeasurementMetadataValue,
    OperationMeasurement,
    OperationMeasurementOutcome,
)
from backend_platform.measurement.persistence import dispatch_measurement_persistence
from backend_platform.measurement.sinks import (
    capture_measurements,
    force_measurement_sink_failure,
    iter_measurement_sinks,
)


class OperationMeter:
    def __init__(
        self,
        *,
        operation_key: str,
        metadata: dict[str, MeasurementMetadataValue],
    ) -> None:
        self.operation_key = operation_key
        self.metadata = metadata
        self.counters: dict[str, int] = {}

    def increment(self, counter_key: str, amount: int = 1) -> None:
        self.counters[counter_key] = self.counters.get(counter_key, 0) + amount


def record_operation_measurement(measurement: OperationMeasurement) -> None:
    for sink in iter_measurement_sinks():
        try:
            sink.record(measurement)
        except Exception:
            logging.getLogger("backend_platform.measurement").exception(
                "Failed to record operation measurement",
                extra={"operation_measurement": measurement.model_dump(mode="json")},
            )
    dispatch_measurement_persistence(measurement)


@contextmanager
def measure_operation(
    operation_key: str,
    *,
    metadata: dict[str, MeasurementMetadataValue] | None = None,
) -> Iterator[OperationMeter]:
    start = perf_counter()
    meter = OperationMeter(
        operation_key=operation_key, metadata={} if metadata is None else metadata
    )
    outcome = OperationMeasurementOutcome.SUCCEEDED
    failure_class: str | None = None
    try:
        yield meter
    except BaseException as exc:
        outcome = OperationMeasurementOutcome.FAILED
        failure_class = type(exc).__name__
        raise
    finally:
        duration_ms = round((perf_counter() - start) * 1000, 3)
        record_operation_measurement(
            OperationMeasurement(
                operation_key=operation_key,
                recorded_at=datetime.now(UTC),
                outcome=outcome,
                duration_ms=duration_ms,
                failure_class=failure_class,
                counters=dict(meter.counters),
                metadata=dict(meter.metadata),
            )
        )


__all__ = [
    "OperationMeter",
    "capture_measurements",
    "force_measurement_sink_failure",
    "measure_operation",
    "record_operation_measurement",
]
