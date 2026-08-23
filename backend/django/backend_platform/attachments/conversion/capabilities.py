from __future__ import annotations

from collections.abc import Iterable
from itertools import islice
from pathlib import Path

from pydantic import Field

from backend_platform.attachments.artifacts.contracts import (
    ArtifactKind,
    ArtifactStatus,
    PreviewSource,
    PreviewType,
)
from backend_platform.contracts import StrictContract

_PDF_ORIGINAL_EXTENSIONS = {
    ".pdf",
}
_PDF_ORIGINAL_MIME_TYPES = {
    "application/pdf",
}

_PDF_CONVERTIBLE_EXTENSIONS = {
    ".csv",
    ".doc",
    ".docm",
    ".docx",
    ".dot",
    ".dotm",
    ".dotx",
    ".htm",
    ".html",
    ".md",
    ".odp",
    ".ods",
    ".odt",
    ".pps",
    ".ppsm",
    ".ppsx",
    ".ppt",
    ".pptm",
    ".pptx",
    ".rtf",
    ".tsv",
    ".txt",
    ".xls",
    ".xlsb",
    ".xlsm",
    ".xlsx",
    ".xml",
}
_PDF_CONVERTIBLE_MIME_TYPES = {
    "application/csv",
    "application/msword",
    "application/rtf",
    "application/vnd.ms-excel",
    "application/vnd.ms-powerpoint",
    "application/vnd.ms-word.document.macroenabled.12",
    "application/vnd.ms-word.template.macroenabled.12",
    "application/vnd.ms-excel.sheet.binary.macroenabled.12",
    "application/vnd.ms-excel.sheet.macroenabled.12",
    "application/vnd.ms-excel.template.macroenabled.12",
    "application/vnd.ms-powerpoint.presentation.macroenabled.12",
    "application/vnd.ms-powerpoint.slideshow.macroenabled.12",
    "application/vnd.ms-powerpoint.template.macroenabled.12",
    "application/vnd.oasis.opendocument.presentation",
    "application/vnd.oasis.opendocument.spreadsheet",
    "application/vnd.oasis.opendocument.text",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.openxmlformats-officedocument.presentationml.slideshow",
    "application/vnd.openxmlformats-officedocument.presentationml.template",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.template",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.template",
    "application/xml",
    "text/csv",
    "text/html",
    "text/markdown",
    "text/plain",
    "text/tab-separated-values",
    "text/xml",
}

_IMAGE_EXTENSIONS = {
    ".avif",
    ".bmp",
    ".dib",
    ".gif",
    ".heic",
    ".heif",
    ".jfif",
    ".jpeg",
    ".jpg",
    ".pjp",
    ".pjpeg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}
_IMAGE_MIME_TYPES = {
    "image/avif",
    "image/bmp",
    "image/gif",
    "image/heic",
    "image/heic-sequence",
    "image/heif",
    "image/heif-sequence",
    "image/jpeg",
    "image/pjpeg",
    "image/png",
    "image/tiff",
    "image/webp",
    "image/x-ms-bmp",
}


class AttachmentPreviewCapability(StrictContract):
    preview_type: PreviewType
    source: PreviewSource
    status: ArtifactStatus
    desired_kinds: tuple[ArtifactKind, ...] = Field(default_factory=tuple)
    reason: str | None = None


def normalize_filename_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def normalize_mime_type(mime_type: str | None) -> str | None:
    return (mime_type or "").lower().strip() or None


def is_pdf_original(*, filename: str, mime_type: str | None) -> bool:
    extension = normalize_filename_extension(filename)
    normalized_mime_type = normalize_mime_type(mime_type)
    return extension in _PDF_ORIGINAL_EXTENSIONS or normalized_mime_type in _PDF_ORIGINAL_MIME_TYPES


def is_supported_image_source(*, filename: str, mime_type: str | None) -> bool:
    extension = normalize_filename_extension(filename)
    normalized_mime_type = normalize_mime_type(mime_type)
    return (
        extension in _IMAGE_EXTENSIONS
        or normalized_mime_type in _IMAGE_MIME_TYPES
        or bool(normalized_mime_type and normalized_mime_type.startswith("image/"))
    )


def is_pdf_convertible_source(*, filename: str, mime_type: str | None) -> bool:
    extension = normalize_filename_extension(filename)
    normalized_mime_type = normalize_mime_type(mime_type)
    return (
        extension in _PDF_CONVERTIBLE_EXTENSIONS
        or normalized_mime_type in _PDF_CONVERTIBLE_MIME_TYPES
    )


def resolve_preview_capability(
    *, filename: str, mime_type: str | None
) -> AttachmentPreviewCapability:
    if is_pdf_original(filename=filename, mime_type=mime_type):
        return AttachmentPreviewCapability(
            preview_type=PreviewType.PDF,
            source=PreviewSource.ORIGINAL,
            status=ArtifactStatus.READY,
        )

    if is_supported_image_source(filename=filename, mime_type=mime_type):
        return AttachmentPreviewCapability(
            preview_type=PreviewType.IMAGE,
            source=PreviewSource.ARTIFACT,
            status=ArtifactStatus.PENDING,
            desired_kinds=(ArtifactKind.PREVIEW_JPEG,),
        )

    if is_pdf_convertible_source(filename=filename, mime_type=mime_type):
        return AttachmentPreviewCapability(
            preview_type=PreviewType.PDF,
            source=PreviewSource.ARTIFACT,
            status=ArtifactStatus.PENDING,
            desired_kinds=(ArtifactKind.PREVIEW_PDF,),
        )

    return AttachmentPreviewCapability(
        preview_type=PreviewType.NONE,
        source=PreviewSource.NONE,
        status=ArtifactStatus.NOT_SUPPORTED,
        reason="preview_not_supported",
    )


def iter_limited_owners(
    owners: Iterable,
    *,
    limit: int | None,
):
    if limit is None:
        yield from owners
        return
    yield from islice(owners, limit)
