from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    AttachmentArtifactOwnerRef,
)
from backend_platform.attachments.artifacts.repositories import AttachmentArtifactRepository
from backend_platform.attachments.conversion.converters import (
    AttachmentArtifactConverterRegistry,
    AttachmentConversionNotSupportedError,
)
from backend_platform.attachments.conversion.source_readers import read_attachment_source
from backend_platform.attachments.conversion.storage import persist_converted_artifact
from backend_platform.measurement import measure_operation


class AttachmentArtifactConversionService:
    def __init__(
        self,
        *,
        repository: AttachmentArtifactRepository | None = None,
        converters: AttachmentArtifactConverterRegistry | None = None,
    ) -> None:
        self.repository = repository or AttachmentArtifactRepository()
        self.converters = converters or AttachmentArtifactConverterRegistry()

    def convert(self, *, owner: AttachmentArtifactOwnerRef, kind: ArtifactKind) -> None:
        metadata = {
            "owner_app": owner.owner_app.value,
            "owner_entity": owner.owner_entity.value,
            "artifact_kind": kind.value,
        }
        with measure_operation("platform.attachment_artifacts.convert", metadata=metadata) as meter:
            try:
                source = read_attachment_source(owner)
                meter.increment("source_reads")
                meter.increment("source_bytes", len(source.content))
                converted = self.converters.convert(kind=kind, source=source)
                meter.increment("converted_bytes", len(converted.content))
                persisted = persist_converted_artifact(owner=owner, material=converted)
                meter.increment("persisted_artifacts")
                meter.increment("persisted_bytes", persisted.file_size)
                self.repository.mark_ready(
                    owner=owner,
                    kind=kind,
                    mime_type=persisted.mime_type,
                    file_size=persisted.file_size,
                    storage_bucket=persisted.storage_bucket,
                    storage_key=persisted.storage_key,
                    checksum=persisted.checksum,
                )
            except AttachmentConversionNotSupportedError as exc:
                self.repository.mark_failed(
                    owner=owner,
                    kind=kind,
                    error_code="conversion_not_supported",
                    error_detail=str(exc),
                )
                meter.increment("conversions_not_supported")
                raise
            except Exception as exc:
                self.repository.mark_failed(
                    owner=owner,
                    kind=kind,
                    error_code="conversion_failed",
                    error_detail=f"{type(exc).__name__}: {exc}",
                )
                meter.increment("conversion_failures")
                raise
