"""Typed admission for inbound signed HTTP bodies.

The transport owns the ordering (raw capture before semantic binding), while a
domain-owned provider owns signature verification and secret access.  The raw
body never enters :class:`ExecutionContext`; handlers receive only a sealed
handle and the domain's typed input contract.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from typing import Protocol

from backend_platform.authorization import ExecutionContext


@dataclass(frozen=True, slots=True)
class SignedBodyHandle:
    digest: str
    byte_length: int
    _raw: bytes = field(repr=False, compare=False)

    @classmethod
    def capture(cls, raw: bytes) -> SignedBodyHandle:
        return cls(sha256(raw).hexdigest(), len(raw), bytes(raw))

    def reveal(self) -> bytes:
        """Return the body only to the domain handler that owns its parsing."""

        return bytes(self._raw)

    @classmethod
    def __get_pydantic_json_schema__(
        cls, core_schema: object, handler: object
    ) -> dict[str, object]:
        del cls, core_schema, handler
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "digest": {"type": "string"},
                "byte_length": {"type": "integer"},
            },
            "required": ["digest", "byte_length"],
        }


class SignedExternalDisabled(RuntimeError):
    """The configured signed integration is intentionally disabled."""


class SignedExternalAdmission(Protocol):
    def admit(self, request: object) -> object: ...

    def context(self, request: object, admitted: object) -> ExecutionContext: ...


__all__ = [
    "SignedBodyHandle",
    "SignedExternalAdmission",
    "SignedExternalDisabled",
]
