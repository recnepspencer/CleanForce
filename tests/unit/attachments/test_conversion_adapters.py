from __future__ import annotations

from uuid import UUID

import pytest
from backend_platform.attachments import (
    ArtifactKind,
    AttachmentArtifactOwnerRef,
    AttachmentArtifactStorage,
    AttachmentPdfRenderer,
    AttachmentSourceDescriptor,
    AttachmentSourceMaterial,
    ConvertedArtifactMaterial,
    PersistedArtifactMaterial,
    clear_attachment_source_readers,
    configure_attachment_conversion,
    get_artifact,
    get_artifact_bytes,
    get_artifact_download_url,
    prepare_attachment_artifacts,
    register_attachment_source_reader,
    run_attachment_artifact_conversion,
)
from backend_platform.attachments.conversion import (
    AttachmentArtifactStorageNotConfiguredError,
    generate_attachment_artifact_download_url,
)
from backend_platform.attachments.conversion import facade as conversion_facade
from backend_platform.attachments.conversion import storage as conversion_storage
from backend_platform.attachments.conversion.converters import (
    AttachmentConversionNotConfiguredError,
    PdfPreviewConverter,
)

pytestmark = pytest.mark.unit


def _source(*, filename: str = "report.docx") -> AttachmentSourceMaterial:
    owner = AttachmentArtifactOwnerRef(
        owner_app="documents",
        owner_entity="attachment",
        owner_id=UUID("00000000-0000-0000-0000-000000000001"),
    )
    return AttachmentSourceMaterial(
        descriptor=AttachmentSourceDescriptor(
            owner=owner,
            filename_original=filename,
            mime_type_original="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
        content=b"source",
    )


def test_pdf_conversion_fails_clearly_until_consumer_renderer_is_supplied() -> None:
    with pytest.raises(
        AttachmentConversionNotConfiguredError,
        match="consumer-owned AttachmentPdfRenderer",
    ):
        PdfPreviewConverter().convert(kind=ArtifactKind.PREVIEW_PDF, source=_source())


@pytest.mark.django_db
def test_public_configuration_drives_conversion_and_delivery(monkeypatch) -> None:
    class Renderer:
        def __init__(self) -> None:
            self.sources: list[AttachmentSourceMaterial] = []

        def render_pdf(self, *, source: AttachmentSourceMaterial) -> bytes:
            self.sources.append(source)
            return b"pdf bytes"

    class Storage:
        def __init__(self) -> None:
            self.materials: list[ConvertedArtifactMaterial] = []

        def persist_converted_artifact(
            self,
            *,
            owner: AttachmentArtifactOwnerRef,
            material: ConvertedArtifactMaterial,
        ) -> PersistedArtifactMaterial:
            assert owner == _source().descriptor.owner
            self.materials.append(material)
            return PersistedArtifactMaterial(
                storage_bucket="consumer-bucket",
                storage_key="consumer-key",
                file_size=len(material.content),
                checksum="consumer-checksum",
                mime_type=material.mime_type,
            )

        def generate_download_url(self, *, storage_bucket: str, storage_key: str) -> str:
            return f"https://download.test/{storage_bucket}/{storage_key}"

        def download_bytes(self, *, storage_bucket: str, storage_key: str) -> bytes:
            return f"{storage_bucket}:{storage_key}".encode()

    renderer = Renderer()
    storage = Storage()
    monkeypatch.setattr(conversion_storage, "_storage", conversion_storage._storage)
    monkeypatch.setattr(
        conversion_facade._conversion_service.converters,
        "pdf_converter",
        conversion_facade._conversion_service.converters.pdf_converter,
    )
    renderer_adapter: AttachmentPdfRenderer = renderer
    storage_adapter: AttachmentArtifactStorage = storage
    configure_attachment_conversion(
        pdf_renderer=renderer_adapter,
        storage=storage_adapter,
    )

    source = _source()
    owner = source.descriptor.owner
    prepare_attachment_artifacts(
        owner=owner,
        original_filename=source.descriptor.filename_original,
        original_mime_type=source.descriptor.mime_type_original,
    )
    register_attachment_source_reader(
        owner.owner_app,
        owner.owner_entity,
        lambda requested_owner: source if requested_owner == owner else _source(),
    )
    try:
        run_attachment_artifact_conversion(owner=owner, kind=ArtifactKind.PREVIEW_PDF)
    finally:
        clear_attachment_source_readers()

    artifact = get_artifact(owner=owner, kind=ArtifactKind.PREVIEW_PDF)
    assert artifact is not None
    assert artifact.storage_key == "consumer-key"
    assert renderer.sources == [source]
    assert [material.content for material in storage.materials] == [b"pdf bytes"]
    assert (
        get_artifact_download_url(owner=owner, kind=ArtifactKind.PREVIEW_PDF)
        == "https://download.test/consumer-bucket/consumer-key"
    )
    assert (
        get_artifact_bytes(
            owner=owner,
            kind=ArtifactKind.PREVIEW_PDF,
        )
        == b"consumer-bucket:consumer-key"
    )


def test_storage_fails_clearly_until_consumer_adapter_is_supplied(monkeypatch) -> None:
    monkeypatch.setattr(
        conversion_storage,
        "_storage",
        conversion_storage._UnconfiguredAttachmentArtifactStorage(),
    )

    with pytest.raises(
        AttachmentArtifactStorageNotConfiguredError,
        match="consumer-owned AttachmentArtifactStorage",
    ):
        generate_attachment_artifact_download_url(
            storage_bucket="bucket",
            storage_key="key",
        )
