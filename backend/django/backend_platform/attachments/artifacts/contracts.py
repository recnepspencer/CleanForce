from __future__ import annotations

from enum import StrEnum
from uuid import UUID

from pydantic import Field, field_validator

from backend_platform.contracts import InputContract, StrictContract


class AttachmentArtifactOwnerApp(StrEnum):
    PLATFORM = "platform"

    @classmethod
    def _missing_(cls, value: object) -> AttachmentArtifactOwnerApp | None:
        if not isinstance(value, str) or not value.strip():
            return None
        member = str.__new__(cls, value)
        member._name_ = value.upper().replace("-", "_")
        member._value_ = value
        cls._value2member_map_[value] = member
        return member


class AttachmentArtifactOwnerEntity(StrEnum):
    ATTACHMENT = "attachment"


class ArtifactKind(StrEnum):
    PREVIEW_PDF = "preview_pdf"
    PREVIEW_JPEG = "preview_jpeg"
    THUMBNAIL_JPEG = "thumbnail_jpeg"


class ArtifactStatus(StrEnum):
    PENDING = "pending"
    READY = "ready"
    FAILED = "failed"
    NOT_SUPPORTED = "not_supported"


class PreviewType(StrEnum):
    PDF = "pdf"
    IMAGE = "image"
    NONE = "none"


class PreviewSource(StrEnum):
    ORIGINAL = "original"
    ARTIFACT = "artifact"
    NONE = "none"


class AttachmentArtifactOwnerRef(InputContract):
    owner_app: AttachmentArtifactOwnerApp
    owner_entity: AttachmentArtifactOwnerEntity
    owner_id: UUID

    @field_validator("owner_app", mode="before")
    @classmethod
    def _normalize_owner_app(
        cls, value: AttachmentArtifactOwnerApp | str
    ) -> AttachmentArtifactOwnerApp | str:
        if isinstance(value, str):
            return AttachmentArtifactOwnerApp(value)
        return value

    @field_validator("owner_entity", mode="before")
    @classmethod
    def _normalize_owner_entity(
        cls,
        value: AttachmentArtifactOwnerEntity | str,
    ) -> AttachmentArtifactOwnerEntity | str:
        if isinstance(value, str):
            return AttachmentArtifactOwnerEntity(value)
        return value


class AttachmentArtifactRecord(InputContract):
    id: UUID
    owner: AttachmentArtifactOwnerRef
    kind: ArtifactKind
    status: ArtifactStatus
    mime_type: str | None = None
    file_size: int | None = None
    storage_bucket: str | None = None
    storage_key: str | None = None
    checksum: str | None = None
    error_code: str | None = None
    error_detail: str | None = None

    @field_validator("kind", mode="before")
    @classmethod
    def _normalize_kind(cls, value: ArtifactKind | str) -> ArtifactKind | str:
        if isinstance(value, str):
            return ArtifactKind(value)
        return value

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, value: ArtifactStatus | str) -> ArtifactStatus | str:
        if isinstance(value, str):
            return ArtifactStatus(value)
        return value


class RegisteredArtifactRecord(InputContract):
    owner: AttachmentArtifactOwnerRef
    kind: ArtifactKind
    status: ArtifactStatus = ArtifactStatus.PENDING

    @field_validator("kind", mode="before")
    @classmethod
    def _normalize_kind(cls, value: ArtifactKind | str) -> ArtifactKind | str:
        if isinstance(value, str):
            return ArtifactKind(value)
        return value

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_status(cls, value: ArtifactStatus | str) -> ArtifactStatus | str:
        if isinstance(value, str):
            return ArtifactStatus(value)
        return value


class AttachmentArtifactRegistrationResult(StrictContract):
    artifact: AttachmentArtifactRecord
    created: bool
    should_dispatch: bool = False


class PreviewDescriptor(StrictContract):
    can_preview: bool
    preview_type: PreviewType
    source: PreviewSource
    status: ArtifactStatus
    artifact_kind: ArtifactKind | None = None
    reason: str | None = None


class ArtifactPlan(StrictContract):
    original_mime_type: str | None = None
    original_filename: str
    desired_kinds: tuple[ArtifactKind, ...] = Field(default_factory=tuple)
    preview_type: PreviewType
    source: PreviewSource
    status: ArtifactStatus
    reason: str | None = None


class AttachmentArtifactPreparation(StrictContract):
    owner: AttachmentArtifactOwnerRef
    plan: ArtifactPlan
    artifacts: tuple[AttachmentArtifactRecord, ...] = Field(default_factory=tuple)
    preview: PreviewDescriptor
    conversion_jobs_dispatched: int = 0


class AttachmentArtifactRebuildResult(StrictContract):
    owner: AttachmentArtifactOwnerRef
    artifacts: tuple[AttachmentArtifactRecord, ...] = Field(default_factory=tuple)
    conversion_jobs_dispatched: int = 0


class AttachmentArtifactInventoryRebuildResult(StrictContract):
    owner_app: AttachmentArtifactOwnerApp
    owner_entity: AttachmentArtifactOwnerEntity
    owners_processed: int = 0
    artifacts_considered: int = 0
    conversion_jobs_dispatched: int = 0


class AttachmentArtifactConversionRequest(StrictContract):
    owner: AttachmentArtifactOwnerRef
    kind: ArtifactKind

    @field_validator("kind", mode="before")
    @classmethod
    def _normalize_kind(cls, value: ArtifactKind | str) -> ArtifactKind | str:
        if isinstance(value, str):
            return ArtifactKind(value)
        return value
