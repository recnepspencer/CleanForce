# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from django.db import transaction
from django.db.models import Case, IntegerField, Q, Value, When

from backend_platform.jobs.config import get_job_runtime_configuration
from backend_platform.jobs.errors import JobHandlerRegistrationConflictError
from backend_platform.jobs.runtime.records import RuntimeQueuedJobRecord
from backend_platform.models import PlatformJobRecord

_JOB_PRIORITY_ANNOTATION = Case(
    When(name="platform.attachment_artifact.convert", then=Value(10)),
    When(name="platform.audit.record_event", then=Value(20)),
    When(name="platform.measurement.record_operation", then=Value(100)),
    default=Value(50),
    output_field=IntegerField(),
)


JobHandler = Callable[[RuntimeQueuedJobRecord], None]

_job_handlers: dict[str, JobHandler] = {}


def register_job_handler(job_name: str, handler: JobHandler) -> None:
    existing = _job_handlers.get(job_name)
    if existing is not None and existing is not handler:
        raise JobHandlerRegistrationConflictError(job_name=job_name)
    _job_handlers[job_name] = handler


def has_job_handler(job_name: str) -> bool:
    return job_name in _job_handlers


def clear_job_handlers() -> None:
    _job_handlers.clear()


def run_pending_jobs(*, limit: int = 100) -> int:
    processed = 0
    while processed < limit:
        job_record = _claim_next_pending_job()
        if job_record is None:
            break
        _execute_job_record(job_record)
        processed += 1
    return processed


def _claim_next_pending_job() -> PlatformJobRecord | None:
    with transaction.atomic():
        runtime = get_job_runtime_configuration()
        now = datetime.now(UTC)
        while True:
            job_record = (
                PlatformJobRecord.objects.annotate(job_priority=_JOB_PRIORITY_ANNOTATION)
                .select_for_update(skip_locked=True)
                .filter(
                    Q(
                        status=PlatformJobRecord.Status.PENDING,
                        available_at__lte=now,
                    )
                    | Q(
                        status=PlatformJobRecord.Status.RUNNING,
                        lease_expires_at__lte=now,
                    )
                )
                .order_by("job_priority", "available_at", "created_at")
                .first()
            )
            if job_record is None:
                return None
            if job_record.attempts >= job_record.max_attempts:
                _mark_job_failed_permanently(
                    job_record,
                    "Job exceeded maximum allowed attempts before a new claim could start.",
                )
                continue
            job_record.status = PlatformJobRecord.Status.RUNNING
            job_record.attempts += 1
            job_record.started_at = now
            job_record.lease_expires_at = now + timedelta(seconds=runtime.lease_seconds)
            job_record.save(update_fields=["status", "attempts", "started_at", "lease_expires_at"])
            return job_record


def _execute_job_record(job_record: PlatformJobRecord) -> None:
    job_name = job_record.name
    handler = _job_handlers.get(job_name)
    if handler is None:
        _mark_job_failed_permanently(job_record, f"No job handler registered for {job_name!r}")
        return

    queued_job = RuntimeQueuedJobRecord(
        record_id=str(job_record.id),
        name=job_name,
        payload=dict(job_record.payload),
        idempotency_key=job_record.idempotency_key,
        metadata=dict(job_record.metadata),
        max_attempts=job_record.max_attempts,
        attempts=job_record.attempts,
    )
    try:
        handler(queued_job)
    except Exception as exc:
        _mark_job_failed(job_record, f"{type(exc).__name__}: {exc}")
        return

    now = datetime.now(UTC)
    PlatformJobRecord.objects.filter(id=str(job_record.id)).update(
        status=PlatformJobRecord.Status.SUCCEEDED,
        lease_expires_at=None,
        finished_at=now,
        last_error=None,
    )


def _mark_job_failed(job_record: PlatformJobRecord, error_message: str) -> None:
    runtime = get_job_runtime_configuration()
    now = datetime.now(UTC)
    if job_record.attempts < job_record.max_attempts:
        PlatformJobRecord.objects.filter(id=str(job_record.id)).update(
            status=PlatformJobRecord.Status.PENDING,
            available_at=now + timedelta(seconds=runtime.retry_backoff_seconds),
            lease_expires_at=None,
            finished_at=None,
            last_error=error_message,
        )
        return

    PlatformJobRecord.objects.filter(id=str(job_record.id)).update(
        status=PlatformJobRecord.Status.FAILED,
        lease_expires_at=None,
        finished_at=now,
        last_error=error_message,
    )


def _mark_job_failed_permanently(job_record: PlatformJobRecord, error_message: str) -> None:
    PlatformJobRecord.objects.filter(id=str(job_record.id)).update(
        status=PlatformJobRecord.Status.FAILED,
        lease_expires_at=None,
        finished_at=datetime.now(UTC),
        last_error=error_message,
    )


__all__ = [
    "JobHandler",
    "clear_job_handlers",
    "has_job_handler",
    "register_job_handler",
    "run_pending_jobs",
]
