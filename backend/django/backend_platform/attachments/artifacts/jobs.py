from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    AttachmentArtifactConversionRequest,
    AttachmentArtifactOwnerRef,
)
from backend_platform.attachments.conversion import run_attachment_artifact_conversion
from backend_platform.jobs import dispatch_job
from backend_platform.jobs.runtime import RuntimeQueuedJobRecord
from backend_platform.persistence.decoding import decode_stored_contract

ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME = "platform.attachment_artifact.convert"


def dispatch_conversion_job(*, owner: AttachmentArtifactOwnerRef, kind: ArtifactKind) -> None:
    request = AttachmentArtifactConversionRequest(owner=owner, kind=kind)

    class _AttachmentArtifactConversionJob:
        name = ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME
        payload = request.model_dump(mode="json")
        idempotency_key = (
            f"{ATTACHMENT_ARTIFACT_CONVERSION_JOB_NAME}:"
            f"{owner.owner_app.value}:{owner.owner_entity.value}:{owner.owner_id}:{kind.value}"
        )
        metadata = {
            "owner_app": owner.owner_app.value,
            "owner_entity": owner.owner_entity.value,
            "artifact_kind": kind.value,
        }
        max_attempts = 3

        def run(self) -> None:
            raise AssertionError(
                "Attachment artifact conversion jobs should run through the platform job runtime."
            )

    dispatch_job(_AttachmentArtifactConversionJob())


def handle_attachment_artifact_conversion_job(job: RuntimeQueuedJobRecord) -> None:
    request = decode_stored_contract(AttachmentArtifactConversionRequest, job.payload)
    run_attachment_artifact_conversion(owner=request.owner, kind=request.kind)
