from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

from pydantic import Field

from backend_platform.contracts import StrictContract


class RuntimeDispatchedJobRecord(StrictContract):
    name: str
    payload: dict[str, Any] = Field(default_factory=dict)
    idempotency_key: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
    max_attempts: int = 3


class RuntimeQueuedJobRecord(RuntimeDispatchedJobRecord):
    record_id: str
    attempts: int


@runtime_checkable
class RuntimePlatformJob(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def payload(self) -> dict[str, Any]: ...

    @property
    def idempotency_key(self) -> str | None: ...

    @property
    def metadata(self) -> dict[str, str]: ...

    @property
    def max_attempts(self) -> int: ...

    def run(self) -> None: ...


__all__ = [
    "RuntimeDispatchedJobRecord",
    "RuntimePlatformJob",
    "RuntimeQueuedJobRecord",
]
