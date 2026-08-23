from __future__ import annotations

from uuid import uuid4

import pytest
from backend_platform.attachments import (
    ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME,
    AttachmentArtifactOwnerRef,
    prepare_attachment_artifacts,
)
from backend_platform.audit import AuditSubject, build_audit_event, record_audit_event
from backend_platform.audit.constants import AUDIT_RECORD_EVENT_JOB_NAME
from backend_platform.jobs import (
    JobHandlerRegistrationConflictError,
    register_job_handler,
    run_pending_jobs,
)
from backend_platform.models import (
    PlatformAttachmentArtifactRecord,
    PlatformAuditEventRecord,
    PlatformJobRecord,
)


@pytest.mark.django_db
def test_database_job_runtime_persists_and_executes_audit_job() -> None:
    event = build_audit_event(
        event_key="test.job_runtime",
        subject=AuditSubject(
            domain="test",
            entity_type="runtime_probe",
            entity_id="probe-1",
        ),
    )

    record_audit_event(event)

    job = PlatformJobRecord.objects.get(name=AUDIT_RECORD_EVENT_JOB_NAME)
    assert job.status == PlatformJobRecord.Status.PENDING
    assert not PlatformAuditEventRecord.objects.filter(id=event.event_id).exists()

    assert run_pending_jobs() == 1

    job.refresh_from_db()
    assert job.status == PlatformJobRecord.Status.SUCCEEDED
    assert PlatformAuditEventRecord.objects.filter(
        id=event.event_id,
        event_key=event.event_key,
    ).exists()


def test_job_handler_registration_rejects_conflicting_replacement() -> None:
    def conflicting_handler(_job) -> None:
        raise AssertionError("must not replace the registered audit handler")

    with pytest.raises(JobHandlerRegistrationConflictError, match=AUDIT_RECORD_EVENT_JOB_NAME):
        register_job_handler(AUDIT_RECORD_EVENT_JOB_NAME, conflicting_handler)


@pytest.mark.django_db
def test_attachment_registration_atomically_persists_its_conversion_job() -> None:
    owner = AttachmentArtifactOwnerRef(
        owner_app="consumer",
        owner_entity="attachment",
        owner_id=uuid4(),
    )

    prepared = prepare_attachment_artifacts(
        owner=owner,
        original_filename="source.txt",
        original_mime_type="text/plain",
    )

    assert prepared.conversion_jobs_dispatched == 1
    assert PlatformAttachmentArtifactRecord.objects.filter(owner_id=owner.owner_id).exists()
    assert PlatformJobRecord.objects.filter(
        name=ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME,
        payload__owner__owner_id=str(owner.owner_id),
    ).exists()


@pytest.mark.django_db
def test_attachment_registration_rolls_back_when_job_enqueue_fails(monkeypatch) -> None:
    owner = AttachmentArtifactOwnerRef(
        owner_app="consumer",
        owner_entity="attachment",
        owner_id=uuid4(),
    )

    def fail_enqueue(_job) -> None:
        raise RuntimeError("job store unavailable")

    monkeypatch.setattr(
        "backend_platform.attachments.artifacts.jobs.dispatch_job",
        fail_enqueue,
    )

    with pytest.raises(RuntimeError, match="job store unavailable"):
        prepare_attachment_artifacts(
            owner=owner,
            original_filename="source.txt",
            original_mime_type="text/plain",
        )

    assert not PlatformAttachmentArtifactRecord.objects.filter(owner_id=owner.owner_id).exists()
    assert not PlatformJobRecord.objects.filter(
        name=ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME,
    ).exists()
