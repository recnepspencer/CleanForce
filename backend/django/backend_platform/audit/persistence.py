from __future__ import annotations

import logging

from backend_platform.audit.constants import AUDIT_RECORD_EVENT_JOB_NAME
from backend_platform.audit.contracts import AuditEvent
from backend_platform.audit.sinks import iter_audit_sinks
from backend_platform.jobs import dispatch_job
from backend_platform.jobs.runtime import RuntimeQueuedJobRecord
from backend_platform.models import PlatformAuditEventRecord
from backend_platform.persistence.decoding import decode_stored_contract


class RecordAuditEventJob:
    def __init__(self, event: AuditEvent) -> None:
        self.event = event

    @property
    def name(self) -> str:
        return AUDIT_RECORD_EVENT_JOB_NAME

    @property
    def payload(self) -> dict[str, object]:
        return self.event.model_dump(mode="json")

    @property
    def idempotency_key(self) -> str:
        return str(self.event.event_id)

    @property
    def metadata(self) -> dict[str, str]:
        return {
            "domain": self.event.subject.domain,
            "entity_type": self.event.subject.entity_type,
        }

    @property
    def max_attempts(self) -> int:
        return 5

    def run(self) -> None:
        persist_audit_event(self.event)


def dispatch_audit_event_persistence(event: AuditEvent) -> None:
    # The job row is the durable audit outbox. Compiled mutations call this
    # while their transaction is open, so the domain write and its audit
    # evidence commit or roll back together. Callers outside a transaction keep
    # the same immediate persistence behavior.
    dispatch_job(RecordAuditEventJob(event))


def persist_audit_event(event: AuditEvent) -> None:
    PlatformAuditEventRecord.objects.update_or_create(
        id=event.event_id,
        defaults={
            "event_key": event.event_key,
            "occurred_at": event.occurred_at,
            "actor_user_id": None if event.actor is None else event.actor.user_id,
            "actor_email": None if event.actor is None else event.actor.email,
            "principal_id": None if event.actor is None else event.actor.principal_id,
            "effective_user_id": None if event.actor is None else event.actor.effective_user_id,
            "effective_email": None if event.actor is None else event.actor.effective_email,
            "is_impersonating": False if event.actor is None else event.actor.is_impersonating,
            "subject_domain": event.subject.domain,
            "subject_entity_type": event.subject.entity_type,
            "subject_entity_id": event.subject.entity_id,
            "outcome": event.outcome.value,
            "metadata": event.metadata,
        },
    )
    for sink in iter_audit_sinks():
        try:
            sink.record(event)
        except Exception:
            logging.getLogger("backend_platform.audit").exception(
                "Failed to deliver audit event to sink",
                extra={"audit_event": event.model_dump(mode="json")},
            )


def _record_audit_event_from_job(job: RuntimeQueuedJobRecord) -> None:
    """Decode and persist one queued audit event for the platform provider."""

    event = decode_stored_contract(AuditEvent, job.payload)
    persist_audit_event(event)
