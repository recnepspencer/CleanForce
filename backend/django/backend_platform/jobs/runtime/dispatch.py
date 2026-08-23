# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Protocol

from django.db import IntegrityError
from django.utils import timezone

from backend_platform.jobs.config import get_job_runtime_configuration
from backend_platform.jobs.errors import JobIdempotencyConflictError
from backend_platform.jobs.runtime.records import (
    RuntimeDispatchedJobRecord,
    RuntimePlatformJob,
)
from backend_platform.models import PlatformJobRecord


class JobDispatcher(Protocol):
    def dispatch(self, job: RuntimePlatformJob) -> None: ...


class InlineJobDispatcher:
    def dispatch(self, job: RuntimePlatformJob) -> None:
        job.run()


class NullJobDispatcher:
    def dispatch(self, job: RuntimePlatformJob) -> None:
        del job


class RecordingJobDispatcher:
    def __init__(self, delegate: JobDispatcher) -> None:
        self.delegate = delegate
        self.records: list[RuntimeDispatchedJobRecord] = []

    def dispatch(self, job: RuntimePlatformJob) -> None:
        self.records.append(
            RuntimeDispatchedJobRecord(
                name=job.name,
                payload=dict(job.payload),
                idempotency_key=job.idempotency_key,
                metadata=dict(job.metadata),
                max_attempts=getattr(
                    job, "max_attempts", get_job_runtime_configuration().default_max_attempts
                ),
            )
        )
        self.delegate.dispatch(job)


class DatabaseJobDispatcher:
    def dispatch(self, job: RuntimePlatformJob) -> None:
        runtime = get_job_runtime_configuration()
        payload = dict(job.payload)
        metadata = dict(job.metadata)
        max_attempts = getattr(job, "max_attempts", runtime.default_max_attempts)
        if job.idempotency_key is None:
            PlatformJobRecord.objects.create(
                name=job.name,
                payload=payload,
                idempotency_key=None,
                metadata=metadata,
                max_attempts=max_attempts,
            )
            return

        try:
            record, created = PlatformJobRecord.objects.get_or_create(
                idempotency_key=job.idempotency_key,
                defaults={
                    "name": job.name,
                    "payload": payload,
                    "metadata": metadata,
                    "max_attempts": max_attempts,
                },
            )
        except IntegrityError:
            record = PlatformJobRecord.objects.get(idempotency_key=job.idempotency_key)
            created = False
        if created:
            return
        if (
            record.name != job.name
            or dict(record.payload) != payload
            or dict(record.metadata) != metadata
            or record.max_attempts != max_attempts
        ):
            raise JobIdempotencyConflictError(
                idempotency_key=job.idempotency_key,
                job_name=job.name,
            )

        if record.status in {PlatformJobRecord.Status.FAILED, PlatformJobRecord.Status.SUCCEEDED}:
            PlatformJobRecord.objects.filter(id=record.id).update(
                status=PlatformJobRecord.Status.PENDING,
                attempts=0,
                available_at=timezone.now(),
                started_at=None,
                lease_expires_at=None,
                finished_at=None,
                last_error=None,
            )


_DEFAULT_DISPATCHER = DatabaseJobDispatcher()
_job_dispatcher: ContextVar[JobDispatcher] = ContextVar(
    "backend_platform_job_dispatcher",
    default=_DEFAULT_DISPATCHER,
)


def dispatch_job(job: RuntimePlatformJob) -> None:
    _job_dispatcher.get().dispatch(job)


@contextmanager
def capture_dispatched_jobs(*, run_jobs: bool = True) -> Iterator[list[RuntimeDispatchedJobRecord]]:
    delegate: JobDispatcher = InlineJobDispatcher() if run_jobs else NullJobDispatcher()
    dispatcher = RecordingJobDispatcher(delegate=delegate)
    token = _job_dispatcher.set(dispatcher)
    try:
        yield dispatcher.records
    finally:
        _job_dispatcher.reset(token)


__all__ = [
    "capture_dispatched_jobs",
    "dispatch_job",
]
