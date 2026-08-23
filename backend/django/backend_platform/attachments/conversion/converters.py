from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from backend_platform.attachments.artifacts.contracts import ArtifactKind
from backend_platform.attachments.conversion.capabilities import (
    is_pdf_convertible_source,
    is_supported_image_source,
)
from backend_platform.attachments.conversion.config import get_attachment_conversion_config
from backend_platform.attachments.conversion.contracts import (
    AttachmentPdfRenderer,
    AttachmentSourceMaterial,
    ConvertedArtifactMaterial,
)

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
except ImportError:
    register_heif_opener = None


class AttachmentConversionError(RuntimeError):
    pass


class AttachmentConversionNotSupportedError(AttachmentConversionError):
    pass


class AttachmentConversionNotConfiguredError(AttachmentConversionError):
    pass


class JpegPreviewConverter:
    def convert(
        self,
        *,
        kind: ArtifactKind,
        source: AttachmentSourceMaterial,
    ) -> ConvertedArtifactMaterial:
        if kind not in {ArtifactKind.PREVIEW_JPEG, ArtifactKind.THUMBNAIL_JPEG}:
            raise AttachmentConversionNotSupportedError(
                f"JPEG converter does not support {kind.value!r}"
            )
        descriptor = source.descriptor
        if not is_supported_image_source(
            filename=descriptor.filename_original,
            mime_type=descriptor.mime_type_original,
        ):
            raise AttachmentConversionNotSupportedError("JPEG conversion requires an image source.")

        config = get_attachment_conversion_config()
        with Image.open(BytesIO(source.content)) as image:
            if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
                background = Image.new("RGB", image.size, (255, 255, 255))
                alpha = image.convert("RGBA")
                background.paste(alpha, mask=alpha.getchannel("A"))
                working = background
            else:
                working = image.convert("RGB")

            max_width = 512 if kind == ArtifactKind.THUMBNAIL_JPEG else config.jpeg_max_width
            max_height = 512 if kind == ArtifactKind.THUMBNAIL_JPEG else config.jpeg_max_height
            working.thumbnail((max_width, max_height))

            buffer = BytesIO()
            working.save(buffer, format="JPEG", quality=config.jpeg_quality, optimize=True)
            output = buffer.getvalue()

        return ConvertedArtifactMaterial(
            kind=kind,
            filename=f"{Path(descriptor.filename_original).stem}.jpg",
            mime_type="image/jpeg",
            content=output,
            metadata={"converter": "platform.jpeg_preview"},
        )


class PdfPreviewConverter:
    def __init__(self, renderer: AttachmentPdfRenderer | None = None) -> None:
        self.renderer = renderer

    def convert(
        self,
        *,
        kind: ArtifactKind,
        source: AttachmentSourceMaterial,
    ) -> ConvertedArtifactMaterial:
        if kind != ArtifactKind.PREVIEW_PDF:
            raise AttachmentConversionNotSupportedError(
                f"PDF converter does not support {kind.value!r}"
            )

        descriptor = source.descriptor
        if not is_pdf_convertible_source(
            filename=descriptor.filename_original,
            mime_type=descriptor.mime_type_original,
        ):
            mime_type = (descriptor.mime_type_original or "").lower()
            raise AttachmentConversionNotSupportedError(
                f"PDF conversion is not supported for {descriptor.filename_original!r} ({mime_type or 'unknown mime'})."
            )

        if self.renderer is None:
            raise AttachmentConversionNotConfiguredError(
                "PDF preview conversion requires a consumer-owned AttachmentPdfRenderer."
            )

        content = self.renderer.render_pdf(source=source)
        return ConvertedArtifactMaterial(
            kind=kind,
            filename=f"{Path(descriptor.filename_original).stem}.pdf",
            mime_type="application/pdf",
            content=content,
            metadata={"converter": "consumer.pdf_renderer"},
        )


class AttachmentArtifactConverterRegistry:
    def __init__(self) -> None:
        self.jpeg_converter = JpegPreviewConverter()
        self.pdf_converter = PdfPreviewConverter()

    def convert(
        self,
        *,
        kind: ArtifactKind,
        source: AttachmentSourceMaterial,
    ) -> ConvertedArtifactMaterial:
        if kind in {ArtifactKind.PREVIEW_JPEG, ArtifactKind.THUMBNAIL_JPEG}:
            return self.jpeg_converter.convert(kind=kind, source=source)
        if kind == ArtifactKind.PREVIEW_PDF:
            return self.pdf_converter.convert(kind=kind, source=source)
        raise AttachmentConversionNotSupportedError(f"No converter registered for {kind.value!r}")
