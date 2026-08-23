"""Transport-neutral resource contracts."""

from backend_platform.resources.contracts import ResourceContract, SourceT
from backend_platform.resources.status import StatusResource

__all__ = [
    "ResourceContract",
    "SourceT",
    "StatusResource",
]
