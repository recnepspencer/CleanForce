from __future__ import annotations

from typing import Generic, TypeVar

from backend_platform.resources.contracts import ResourceContract

StatusSourceT = TypeVar("StatusSourceT")


class StatusResource(ResourceContract[StatusSourceT], Generic[StatusSourceT]):
    status: str
    detail: str | None = None

    @classmethod
    def from_source(cls, source: StatusSourceT) -> StatusResource[StatusSourceT]:
        raw_status = getattr(source, "status", None)
        if raw_status is None:
            raise TypeError(f"{type(source).__name__} must expose a status attribute.")
        status_value = getattr(raw_status, "value", raw_status)
        raw_detail = getattr(source, "detail", None)
        return cls.build(
            source,
            status=str(status_value),
            detail=None if raw_detail is None else str(raw_detail),
        )


__all__ = [
    "StatusResource",
]
