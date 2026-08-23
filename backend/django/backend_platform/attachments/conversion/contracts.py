from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from pydantic import Field

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    AttachmentArtifactOwnerRef,
)
from backend_platform.contracts import StrictContract


class AttachmentSourceDescriptor(StrictContract):
    owner: AttachmentArtifactOwnerRef
    filename_original: str
    mime_type_original: str | None = None
    checksum_original: str | None = None


class AttachmentSourceMaterial(StrictContract):
    descriptor: AttachmentSourceDescriptor
    content: bytes


class ConvertedArtifactMaterial(StrictContract):
    kind: ArtifactKind
    filename: str
    mime_type: str
    content: bytes
    metadata: dict[str, str] = Field(default_factory=dict)


class PersistedArtifactMaterial(StrictContract):
    storage_bucket: str
    storage_key: str
    file_size: int
    checksum: str
    mime_type: str


class AttachmentPdfRenderer(Protocol):
    """Consumer-owned renderer for source material that should become a PDF."""

    def render_pdf(self, *, source: AttachmentSourceMaterial) -> bytes: ...


class AttachmentArtifactStorage(Protocol):
    """Consumer-owned persistence and delivery for converted artifacts."""

    def persist_converted_artifact(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        material: ConvertedArtifactMaterial,
    ) -> PersistedArtifactMaterial: ...

    def generate_download_url(self, *, storage_bucket: str, storage_key: str) -> str: ...

    def download_bytes(self, *, storage_bucket: str, storage_key: str) -> bytes: ...


class AttachmentArtifactSourceReader(Protocol):
    def __call__(self, owner: AttachmentArtifactOwnerRef) -> AttachmentSourceMaterial: ...


class AttachmentArtifactSourceDescriptorReader(Protocol):
    def __call__(self, owner: AttachmentArtifactOwnerRef) -> AttachmentSourceDescriptor: ...


class AttachmentArtifactOwnerInventoryReader(Protocol):
    def __call__(self) -> Iterable[AttachmentArtifactOwnerRef]: ...


class AttachmentArtifactConverter(Protocol):
    def convert(
        self,
        *,
        kind: ArtifactKind,
        source: AttachmentSourceMaterial,
    ) -> ConvertedArtifactMaterial: ...
