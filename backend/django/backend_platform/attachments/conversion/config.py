from __future__ import annotations

from functools import lru_cache

from backend_platform.contracts import StrictContract


class AttachmentConversionConfig(StrictContract):
    jpeg_quality: int = 85
    jpeg_max_width: int = 2400
    jpeg_max_height: int = 2400


@lru_cache(maxsize=1)
def get_attachment_conversion_config() -> AttachmentConversionConfig:
    """Return generic image-conversion defaults.

    External renderers and artifact storage are deliberately not represented
    here. Consumers supply those capabilities through typed adapters.
    """
    return AttachmentConversionConfig()
