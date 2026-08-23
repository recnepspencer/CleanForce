from __future__ import annotations

from backend_platform.attachments.artifacts.contracts import AttachmentArtifactOwnerRef
from backend_platform.attachments.conversion.contracts import (
    AttachmentArtifactStorage,
    ConvertedArtifactMaterial,
    PersistedArtifactMaterial,
)


class AttachmentArtifactStorageNotConfiguredError(RuntimeError):
    """Raised when a consumer has not supplied artifact persistence."""


class _UnconfiguredAttachmentArtifactStorage:
    def _raise(self) -> None:
        raise AttachmentArtifactStorageNotConfiguredError(
            "Attachment artifact storage requires a consumer-owned "
            "AttachmentArtifactStorage adapter."
        )

    def persist_converted_artifact(
        self,
        *,
        owner: AttachmentArtifactOwnerRef,
        material: ConvertedArtifactMaterial,
    ) -> PersistedArtifactMaterial:
        del owner, material
        self._raise()

    def generate_download_url(self, *, storage_bucket: str, storage_key: str) -> str:
        del storage_bucket, storage_key
        self._raise()

    def download_bytes(self, *, storage_bucket: str, storage_key: str) -> bytes:
        del storage_bucket, storage_key
        self._raise()


_storage: AttachmentArtifactStorage = _UnconfiguredAttachmentArtifactStorage()


def configure_attachment_artifact_storage(storage: AttachmentArtifactStorage) -> None:
    global _storage
    _storage = storage


def _configured_storage() -> AttachmentArtifactStorage:
    return _storage


def persist_converted_artifact(
    *,
    owner: AttachmentArtifactOwnerRef,
    material: ConvertedArtifactMaterial,
) -> PersistedArtifactMaterial:
    return _configured_storage().persist_converted_artifact(
        owner=owner,
        material=material,
    )


def generate_artifact_download_url(*, storage_bucket: str, storage_key: str) -> str:
    return _configured_storage().generate_download_url(
        storage_bucket=storage_bucket,
        storage_key=storage_key,
    )


def download_artifact_bytes(*, storage_bucket: str, storage_key: str) -> bytes:
    return _configured_storage().download_bytes(
        storage_bucket=storage_bucket,
        storage_key=storage_key,
    )
