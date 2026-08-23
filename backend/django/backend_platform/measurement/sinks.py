from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Protocol, cast

from backend_platform.measurement.contracts import OperationMeasurement


class MeasurementSink(Protocol):
    def record(self, measurement: OperationMeasurement) -> None: ...


class LoggingMeasurementSink:
    def __init__(self) -> None:
        self.logger = logging.getLogger("backend_platform.measurement")

    def record(self, measurement: OperationMeasurement) -> None:
        self.logger.info(
            "operation_measurement",
            extra={"operation_measurement": measurement.model_dump(mode="json")},
        )


class InMemoryMeasurementSink:
    def __init__(self) -> None:
        self.measurements: list[OperationMeasurement] = []

    def record(self, measurement: OperationMeasurement) -> None:
        self.measurements.append(measurement)


class FailingMeasurementSink:
    def record(self, measurement: OperationMeasurement) -> None:
        del measurement
        raise RuntimeError("Measurement sink failure")


_measurement_sinks: ContextVar[tuple[MeasurementSink, ...]] = ContextVar(
    "backend_platform_measurement_sinks",
    default=(),
)


def iter_measurement_sinks() -> tuple[MeasurementSink, ...]:
    return (LoggingMeasurementSink(), *_measurement_sinks.get())


@contextmanager
def capture_measurements() -> Iterator[list[OperationMeasurement]]:
    sink = InMemoryMeasurementSink()
    active_sinks = _measurement_sinks.get()
    token = _measurement_sinks.set(cast(tuple[MeasurementSink, ...], (*active_sinks, sink)))
    try:
        yield sink.measurements
    finally:
        _measurement_sinks.reset(token)


@contextmanager
def force_measurement_sink_failure() -> Iterator[None]:
    sink = FailingMeasurementSink()
    active_sinks = _measurement_sinks.get()
    token = _measurement_sinks.set(cast(tuple[MeasurementSink, ...], (*active_sinks, sink)))
    try:
        yield
    finally:
        _measurement_sinks.reset(token)
