from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import (
    AttachmentArtifactOwnerRef,
    AttachmentArtifactRecord,
    AttachmentArtifactRegistrationResult,
    RegisteredArtifactRecord,
)
from backend_platform.models import PlatformAttachmentArtifactRecord


def _to_contract(record: PlatformAttachmentArtifactRecord) -> AttachmentArtifactRecord:
    return AttachmentArtifactRecord.model_validate(
        {
            "id": record.id,
            "owner": {
                "owner_app": record.owner_app,
                "owner_entity": record.owner_entity,
                "owner_id": record.owner_id,
            },
            "kind": record.kind,
            "status": record.status,
            "mime_type": record.mime_type,
            "file_size": record.file_size,
            "storage_bucket": record.storage_bucket,
            "storage_key": record.storage_key,
            "checksum": record.checksum,
            "error_code": record.error_code,
            "error_detail": record.error_detail,
        }
    )


class AttachmentArtifactRepository:
    def register(
        self, registration: RegisteredArtifactRecord
    ) -> AttachmentArtifactRegistrationResult:
        record, created = PlatformAttachmentArtifactRecord.objects.get_or_create(
            owner_app=registration.owner.owner_app,
            owner_entity=registration.owner.owner_entity,
            owner_id=registration.owner.owner_id,
            kind=registration.kind,
            defaults={
                "status": registration.status,
                "mime_type": None,
                "file_size": None,
                "storage_bucket": None,
                "storage_key": None,
                "checksum": None,
                "error_code": None,
                "error_detail": None,
            },
        )
        return AttachmentArtifactRegistrationResult(
            artifact=_to_contract(record),
            created=created,
            should_dispatch=created,
        )

    def list_for_owner(
        self, owner: AttachmentArtifactOwnerRef
    ) -> tuple[AttachmentArtifactRecord, ...]:
        queryset = PlatformAttachmentArtifactRecord.objects.filter(
            owner_app=owner.owner_app,
            owner_entity=owner.owner_entity,
            owner_id=owner.owner_id,
        ).order_by("kind")
        return tuple(_to_contract(record) for record in queryset)

    def get(self, *, owner: AttachmentArtifactOwnerRef, kind) -> AttachmentArtifactRecord | None:
        try:
            record = self._require(owner=owner, kind=kind)
        except PlatformAttachmentArtifactRecord.DoesNotExist:
            return None
        return _to_contract(record)

    def mark_ready(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        kind,
        mime_type: str,
        file_size: int,
        storage_bucket: str,
        storage_key: str,
        checksum: str | None,
    ) -> AttachmentArtifactRecord:
        record = self._require(owner=owner, kind=kind)
        record.status = PlatformAttachmentArtifactRecord.Status.READY
        record.mime_type = mime_type
        record.file_size = file_size
        record.storage_bucket = storage_bucket
        record.storage_key = storage_key
        record.checksum = checksum
        record.error_code = None
        record.error_detail = None
        record.save(
            update_fields=[
                "status",
                "mime_type",
                "file_size",
                "storage_bucket",
                "storage_key",
                "checksum",
                "error_code",
                "error_detail",
                "updated_at",
            ]
        )
        return _to_contract(record)

    def mark_failed(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        kind,
        error_code: str,
        error_detail: str | None = None,
    ) -> AttachmentArtifactRecord:
        record = self._require(owner=owner, kind=kind)
        record.status = PlatformAttachmentArtifactRecord.Status.FAILED
        record.error_code = error_code
        record.error_detail = error_detail
        record.save(update_fields=["status", "error_code", "error_detail", "updated_at"])
        return _to_contract(record)

    def queue_for_rebuild(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        kind,
        force: bool = False,
    ) -> AttachmentArtifactRegistrationResult:
        record, created = PlatformAttachmentArtifactRecord.objects.get_or_create(
            owner_app=owner.owner_app,
            owner_entity=owner.owner_entity,
            owner_id=owner.owner_id,
            kind=kind,
            defaults={
                "status": PlatformAttachmentArtifactRecord.Status.PENDING,
                "mime_type": None,
                "file_size": None,
                "storage_bucket": None,
                "storage_key": None,
                "checksum": None,
                "error_code": None,
                "error_detail": None,
            },
        )

        if created:
            return AttachmentArtifactRegistrationResult(
                artifact=_to_contract(record),
                created=True,
                should_dispatch=True,
            )

        should_requeue = force or record.status == PlatformAttachmentArtifactRecord.Status.FAILED
        if should_requeue:
            record.status = PlatformAttachmentArtifactRecord.Status.PENDING
            record.error_code = None
            record.error_detail = None
            if force:
                record.mime_type = None
                record.file_size = None
                record.storage_bucket = None
                record.storage_key = None
                record.checksum = None
            record.save(
                update_fields=[
                    "status",
                    "mime_type",
                    "file_size",
                    "storage_bucket",
                    "storage_key",
                    "checksum",
                    "error_code",
                    "error_detail",
                    "updated_at",
                ]
            )

        return AttachmentArtifactRegistrationResult(
            artifact=_to_contract(record),
            created=False,
            should_dispatch=should_requeue,
        )

    def _require(
        self, *, owner: AttachmentArtifactOwnerRef, kind
    ) -> PlatformAttachmentArtifactRecord:
        return PlatformAttachmentArtifactRecord.objects.get(
            owner_app=owner.owner_app,
            owner_entity=owner.owner_entity,
            owner_id=owner.owner_id,
            kind=kind,
        )
