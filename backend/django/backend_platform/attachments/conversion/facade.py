from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    AttachmentArtifactOwnerApp,
    AttachmentArtifactOwnerEntity,
    AttachmentArtifactOwnerRef,
)
from backend_platform.attachments.conversion.contracts import (
    AttachmentArtifactOwnerInventoryReader,
    AttachmentArtifactSourceDescriptorReader,
    AttachmentArtifactSourceReader,
    AttachmentArtifactStorage,
    AttachmentPdfRenderer,
)
from backend_platform.attachments.conversion.converters import PdfPreviewConverter
from backend_platform.attachments.conversion.orchestration import (
    AttachmentArtifactConversionService,
)
from backend_platform.attachments.conversion.source_readers import (
    clear_source_readers,
    list_attachment_source_owners,
    register_owner_inventory_reader,
    register_source_descriptor_reader,
    register_source_reader,
)
from backend_platform.attachments.conversion.storage import (
    configure_attachment_artifact_storage,
    download_artifact_bytes,
    generate_artifact_download_url,
)

_conversion_service = AttachmentArtifactConversionService()


def register_attachment_source_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactSourceReader,
) -> None:
    register_source_reader(owner_app, owner_entity, reader)


def register_attachment_source_descriptor_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactSourceDescriptorReader,
) -> None:
    register_source_descriptor_reader(owner_app, owner_entity, reader)


def register_attachment_owner_inventory_reader(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
    reader: AttachmentArtifactOwnerInventoryReader,
) -> None:
    register_owner_inventory_reader(owner_app, owner_entity, reader)


def clear_attachment_source_readers() -> None:
    clear_source_readers()


def configure_attachment_conversion(
    *,
    pdf_renderer: AttachmentPdfRenderer | None = None,
    storage: AttachmentArtifactStorage | None = None,
) -> None:
    """Configure consumer-owned infrastructure used by the conversion facade."""
    if pdf_renderer is not None:
        _conversion_service.converters.pdf_converter = PdfPreviewConverter(pdf_renderer)
    if storage is not None:
        configure_attachment_artifact_storage(storage)


def run_attachment_artifact_conversion(
    *,
    owner: AttachmentArtifactOwnerRef,
    kind: ArtifactKind,
) -> None:
    _conversion_service.convert(owner=owner, kind=kind)


def generate_attachment_artifact_download_url(*, storage_bucket: str, storage_key: str) -> str:
    return generate_artifact_download_url(
        storage_bucket=storage_bucket,
        storage_key=storage_key,
    )


def download_attachment_artifact_bytes(*, storage_bucket: str, storage_key: str) -> bytes:
    return download_artifact_bytes(
        storage_bucket=storage_bucket,
        storage_key=storage_key,
    )


def list_attachment_owners(
    owner_app: AttachmentArtifactOwnerApp,
    owner_entity: AttachmentArtifactOwnerEntity,
) -> tuple[AttachmentArtifactOwnerRef, ...]:
    return list_attachment_source_owners(owner_app, owner_entity)
