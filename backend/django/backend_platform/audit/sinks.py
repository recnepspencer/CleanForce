from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Protocol

from backend_platform.audit.contracts import AuditEvent


class AuditSink(Protocol):
    def record(self, event: AuditEvent) -> None: ...


class LoggingAuditSink:
    def __init__(self) -> None:
        self.logger = logging.getLogger("backend_platform.audit")

    def record(self, event: AuditEvent) -> None:
        self.logger.info("audit_event", extra={"audit_event": event.model_dump(mode="json")})


class InMemoryAuditSink:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    def record(self, event: AuditEvent) -> None:
        self.events.append(event)


class FailingAuditSink:
    def record(self, event: AuditEvent) -> None:
        del event
        raise RuntimeError("Audit sink failure")


_audit_sinks: ContextVar[tuple[AuditSink, ...]] = ContextVar(
    "backend_platform_audit_sinks",
    default=(),
)


def iter_audit_sinks() -> tuple[AuditSink, ...]:
    return (LoggingAuditSink(), *_audit_sinks.get())


@contextmanager
def capture_audit_events() -> Iterator[list[AuditEvent]]:
    sink = InMemoryAuditSink()
    active_sinks = _audit_sinks.get()
    token = _audit_sinks.set((*active_sinks, sink))
    try:
        yield sink.events
    finally:
        _audit_sinks.reset(token)


@contextmanager
def force_audit_sink_failure() -> Iterator[None]:
    sink = FailingAuditSink()
    active_sinks = _audit_sinks.get()
    token = _audit_sinks.set((*active_sinks, sink))
    try:
        yield
    finally:
        _audit_sinks.reset(token)
