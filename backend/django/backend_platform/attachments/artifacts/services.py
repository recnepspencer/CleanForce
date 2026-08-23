from __future__ import annotations

from django.db import transaction

from backend_platform.attachments.artifacts.contracts import (
    ArtifactPlan,
    ArtifactStatus,
    AttachmentArtifactInventoryRebuildResult,
    AttachmentArtifactOwnerRef,
    AttachmentArtifactPreparation,
    AttachmentArtifactRebuildResult,
    AttachmentArtifactRecord,
    AttachmentArtifactRegistrationResult,
    PreviewDescriptor,
    PreviewSource,
    PreviewType,
    RegisteredArtifactRecord,
)
from backend_platform.attachments.artifacts.jobs import dispatch_conversion_job
from backend_platform.attachments.artifacts.repositories import AttachmentArtifactRepository
from backend_platform.attachments.conversion.capabilities import (
    iter_limited_owners,
    resolve_preview_capability,
)
from backend_platform.attachments.conversion.source_readers import (
    list_attachment_source_owners,
    read_attachment_source_descriptor,
)
from backend_platform.measurement import measure_operation


class AttachmentArtifactPlanner:
    def build_plan(self, *, original_filename: str, original_mime_type: str | None) -> ArtifactPlan:
        capability = resolve_preview_capability(
            filename=original_filename, mime_type=original_mime_type
        )
        return ArtifactPlan(
            original_mime_type=original_mime_type,
            original_filename=original_filename,
            preview_type=capability.preview_type,
            source=capability.source,
            status=capability.status,
            desired_kinds=capability.desired_kinds,
            reason=capability.reason,
        )


class AttachmentArtifactRegistrationService:
    def __init__(self, repository: AttachmentArtifactRepository | None = None) -> None:
        self.repository = repository or AttachmentArtifactRepository()

    def register_pending_artifacts(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        plan: ArtifactPlan,
    ) -> tuple[AttachmentArtifactRegistrationResult, ...]:
        if not plan.desired_kinds:
            return ()
        return tuple(
            self.repository.register(
                RegisteredArtifactRecord(owner=owner, kind=kind, status=ArtifactStatus.PENDING)
            )
            for kind in plan.desired_kinds
        )


class AttachmentArtifactPreviewService:
    def build_preview_descriptor(
        self,
        *,
        plan: ArtifactPlan,
        artifacts: tuple[AttachmentArtifactRecord, ...],
    ) -> PreviewDescriptor:
        if plan.source == PreviewSource.ORIGINAL:
            return PreviewDescriptor(
                can_preview=True,
                preview_type=plan.preview_type,
                source=plan.source,
                status=plan.status,
            )

        if plan.source == PreviewSource.NONE:
            return PreviewDescriptor(
                can_preview=False,
                preview_type=PreviewType.NONE,
                source=PreviewSource.NONE,
                status=plan.status,
                reason=plan.reason,
            )

        artifacts_by_kind = {artifact.kind: artifact for artifact in artifacts}
        for desired_kind in plan.desired_kinds:
            artifact = artifacts_by_kind.get(desired_kind)
            if artifact is None:
                continue
            return PreviewDescriptor(
                can_preview=artifact.status == ArtifactStatus.READY,
                preview_type=plan.preview_type,
                source=PreviewSource.ARTIFACT,
                status=artifact.status,
                artifact_kind=artifact.kind,
                reason=artifact.error_code,
            )

        return PreviewDescriptor(
            can_preview=False,
            preview_type=plan.preview_type,
            source=plan.source,
            status=ArtifactStatus.PENDING,
            artifact_kind=plan.desired_kinds[0] if plan.desired_kinds else None,
            reason="artifact_not_registered",
        )


class AttachmentArtifactWorkflowService:
    def __init__(
        self,
        *,
        planner: AttachmentArtifactPlanner | None = None,
        registration_service: AttachmentArtifactRegistrationService | None = None,
        preview_service: AttachmentArtifactPreviewService | None = None,
    ) -> None:
        self.planner = planner or AttachmentArtifactPlanner()
        self.registration_service = registration_service or AttachmentArtifactRegistrationService()
        self.preview_service = preview_service or AttachmentArtifactPreviewService()

    @transaction.atomic
    def prepare(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        original_filename: str,
        original_mime_type: str | None,
    ) -> AttachmentArtifactPreparation:
        metadata = {
            "owner_app": owner.owner_app.value,
            "owner_entity": owner.owner_entity.value,
        }
        with measure_operation("platform.attachment_artifacts.prepare", metadata=metadata) as meter:
            plan = self.planner.build_plan(
                original_filename=original_filename,
                original_mime_type=original_mime_type,
            )
            meter.increment("artifact_plan_requests")
            meter.increment("desired_artifact_count", len(plan.desired_kinds))
            registrations = self.registration_service.register_pending_artifacts(
                owner=owner, plan=plan
            )
            artifacts = tuple(registration.artifact for registration in registrations)
            meter.increment(
                "artifacts_registered",
                sum(1 for registration in registrations if registration.created),
            )
            jobs_dispatched = 0
            for registration in registrations:
                artifact = registration.artifact
                if artifact.status != ArtifactStatus.PENDING:
                    continue
                if not registration.should_dispatch:
                    continue
                dispatch_conversion_job(owner=artifact.owner, kind=artifact.kind)
                jobs_dispatched += 1
            meter.increment("conversion_jobs_dispatched", jobs_dispatched)
            preview = self.preview_service.build_preview_descriptor(plan=plan, artifacts=artifacts)
            return AttachmentArtifactPreparation(
                owner=owner,
                plan=plan,
                artifacts=artifacts,
                preview=preview,
                conversion_jobs_dispatched=jobs_dispatched,
            )

    def prepare_for_owner(
        self, *, owner: AttachmentArtifactOwnerRef
    ) -> AttachmentArtifactPreparation:
        descriptor = read_attachment_source_descriptor(owner)
        return self.prepare(
            owner=owner,
            original_filename=descriptor.filename_original,
            original_mime_type=descriptor.mime_type_original,
        )

    @transaction.atomic
    def rebuild_for_owner(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        force: bool = False,
    ) -> AttachmentArtifactRebuildResult:
        descriptor = read_attachment_source_descriptor(owner)
        metadata = {
            "owner_app": owner.owner_app.value,
            "owner_entity": owner.owner_entity.value,
            "force": force,
        }
        with measure_operation(
            "platform.attachment_artifacts.rebuild_owner", metadata=metadata
        ) as meter:
            plan = self.planner.build_plan(
                original_filename=descriptor.filename_original,
                original_mime_type=descriptor.mime_type_original,
            )
            meter.increment("artifact_plan_requests")
            meter.increment("desired_artifact_count", len(plan.desired_kinds))

            artifacts: list[AttachmentArtifactRecord] = []
            jobs_dispatched = 0
            for kind in plan.desired_kinds:
                registration = self.registration_service.repository.queue_for_rebuild(
                    owner=owner,
                    kind=kind,
                    force=force,
                )
                artifacts.append(registration.artifact)
                if registration.artifact.status != ArtifactStatus.PENDING:
                    continue
                if not registration.should_dispatch:
                    continue
                dispatch_conversion_job(
                    owner=registration.artifact.owner, kind=registration.artifact.kind
                )
                jobs_dispatched += 1

            meter.increment("artifacts_considered", len(artifacts))
            meter.increment("conversion_jobs_dispatched", jobs_dispatched)
            return AttachmentArtifactRebuildResult(
                owner=owner,
                artifacts=tuple(artifacts),
                conversion_jobs_dispatched=jobs_dispatched,
            )

    def rebuild_inventory(
        self,
        *,
        owner_app,
        owner_entity,
        force: bool = False,
        limit: int | None = None,
    ) -> AttachmentArtifactInventoryRebuildResult:
        metadata = {
            "owner_app": owner_app.value,
            "owner_entity": owner_entity.value,
            "force": force,
        }
        with measure_operation(
            "platform.attachment_artifacts.rebuild_inventory", metadata=metadata
        ) as meter:
            owners = tuple(
                iter_limited_owners(
                    list_attachment_source_owners(owner_app, owner_entity), limit=limit
                )
            )
            meter.increment("owners_loaded", len(owners))

            owners_processed = 0
            artifacts_considered = 0
            jobs_dispatched = 0
            for owner in owners:
                result = self.rebuild_for_owner(owner=owner, force=force)
                owners_processed += 1
                artifacts_considered += len(result.artifacts)
                jobs_dispatched += result.conversion_jobs_dispatched

            meter.increment("owners_processed", owners_processed)
            meter.increment("artifacts_considered", artifacts_considered)
            meter.increment("conversion_jobs_dispatched", jobs_dispatched)
            return AttachmentArtifactInventoryRebuildResult(
                owner_app=owner_app,
                owner_entity=owner_entity,
                owners_processed=owners_processed,
                artifacts_considered=artifacts_considered,
                conversion_jobs_dispatched=jobs_dispatched,
            )
