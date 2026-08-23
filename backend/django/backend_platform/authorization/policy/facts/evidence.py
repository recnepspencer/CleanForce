from __future__ import annotations

from backend_platform.contracts import StrictContract


class AccessEvidenceRecord(StrictContract):
    kind: str
    value: str


__all__ = ["AccessEvidenceRecord"]
