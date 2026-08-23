from __future__ import annotations

from backend_platform.audit.contracts import AuditEvent
from backend_platform.audit.persistence import dispatch_audit_event_persistence


def record_audit_event(event: AuditEvent) -> None:
    dispatch_audit_event_persistence(event)
