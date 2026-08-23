from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    ArtifactPlan,
    AttachmentArtifactConversionRequest,
    AttachmentArtifactInventoryRebuildResult,
    AttachmentArtifactOwnerApp,
    AttachmentArtifactOwnerEntity,
    AttachmentArtifactOwnerRef,
    AttachmentArtifactPreparation,
    AttachmentArtifactRebuildResult,
    AttachmentArtifactRecord,
    PreviewDescriptor,
)
from backend_platform.attachments.artifacts.repositories import AttachmentArtifactRepository
from backend_platform.attachments.artifacts.services import (
    AttachmentArtifactPlanner,
    AttachmentArtifactPreviewService,
    AttachmentArtifactRegistrationService,
    AttachmentArtifactWorkflowService,
)
from backend_platform.attachments.conversion.facade import (
    download_attachment_artifact_bytes,
    generate_attachment_artifact_download_url,
)

_repository = AttachmentArtifactRepository()
_planner = AttachmentArtifactPlanner()
_registration_service = AttachmentArtifactRegistrationService(repository=_repository)
_preview_service = AttachmentArtifactPreviewService()
_workflow_service = AttachmentArtifactWorkflowService(
    planner=_planner,
    registration_service=_registration_service,
    preview_service=_preview_service,
)


def build_artifact_plan(*, original_filename: str, original_mime_type: str | None) -> ArtifactPlan:
    return _planner.build_plan(
        original_filename=original_filename,
        original_mime_type=original_mime_type,
    )


def list_artifacts_for_owner(
    owner: AttachmentArtifactOwnerRef,
) -> tuple[AttachmentArtifactRecord, ...]:
    return _repository.list_for_owner(owner)


def get_artifact(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
) -> AttachmentArtifactRecord | None:
    return _repository.get(owner=owner, kind=kind)


def mark_artifact_ready(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
    mime_type: str,
    file_size: int,
    storage_bucket: str,
    storage_key: str,
    checksum: str | None,
) -> AttachmentArtifactRecord:
    return _repository.mark_ready(
        owner=owner,
        kind=kind,
        mime_type=mime_type,
        file_size=file_size,
        storage_bucket=storage_bucket,
        storage_key=storage_key,
        checksum=checksum,
    )


def mark_artifact_failed(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
    error_code: str,
    error_detail: str | None = None,
) -> AttachmentArtifactRecord:
    return _repository.mark_failed(
        owner=owner,
        kind=kind,
        error_code=error_code,
        error_detail=error_detail,
    )


def build_preview_descriptor(
    *,
    plan: ArtifactPlan,
    artifacts: tuple[AttachmentArtifactRecord, ...],
) -> PreviewDescriptor:
    return _preview_service.build_preview_descriptor(plan=plan, artifacts=artifacts)


def prepare_attachment_artifacts(
    *,
    owner: AttachmentArtifactOwnerRef,
    original_filename: str,
    original_mime_type: str | None,
) -> AttachmentArtifactPreparation:
    return _workflow_service.prepare(
        owner=owner,
        original_filename=original_filename,
        original_mime_type=original_mime_type,
    )


def prepare_attachment_artifacts_for_owner(
    *, owner: AttachmentArtifactOwnerRef
) -> AttachmentArtifactPreparation:
    return _workflow_service.prepare_for_owner(owner=owner)


def rebuild_attachment_artifacts_for_owner(
    *,
    owner: AttachmentArtifactOwnerRef,
    force: bool = False,
) -> AttachmentArtifactRebuildResult:
    return _workflow_service.rebuild_for_owner(owner=owner, force=force)


def rebuild_attachment_artifacts_for_inventory(
    *,
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    force: bool = False,
    limit: int | None = None,
) -> AttachmentArtifactInventoryRebuildResult:
    return _workflow_service.rebuild_inventory(
        owner_app=owner_app,
        owner_entity=owner_entity,
        force=force,
        limit=limit,
    )


def get_artifact_download_url(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
) -> str | None:
    artifact = _repository.get(owner=owner, kind=kind)
    if artifact is None or artifact.storage_bucket is None or artifact.storage_key is None:
        return None
    return generate_attachment_artifact_download_url(
        storage_bucket=artifact.storage_bucket,
        storage_key=artifact.storage_key,
    )


def get_artifact_bytes(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
) -> bytes | None:
    artifact = _repository.get(owner=owner, kind=kind)
    if artifact is None or artifact.storage_bucket is None or artifact.storage_key is None:
        return None
    return download_attachment_artifact_bytes(
        storage_bucket=artifact.storage_bucket,
        storage_key=artifact.storage_key,
    )


__all__ = [
    "ArtifactKind",
    "AttachmentArtifactConversionRequest",
    "AttachmentArtifactInventoryRebuildResult",
    "AttachmentArtifactOwnerApp",
    "AttachmentArtifactOwnerEntity",
    "AttachmentArtifactOwnerRef",
    "AttachmentArtifactPreparation",
    "AttachmentArtifactRebuildResult",
    "AttachmentArtifactRecord",
    "PreviewDescriptor",
    "build_artifact_plan",
    "build_preview_descriptor",
    "get_artifact",
    "get_artifact_bytes",
    "get_artifact_download_url",
    "list_artifacts_for_owner",
    "mark_artifact_failed",
    "mark_artifact_ready",
    "prepare_attachment_artifacts",
    "prepare_attachment_artifacts_for_owner",
    "rebuild_attachment_artifacts_for_inventory",
    "rebuild_attachment_artifacts_for_owner",
]
