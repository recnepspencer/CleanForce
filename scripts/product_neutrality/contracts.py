"""Stable contracts for the product-neutrality verifier."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NeutralityDiagnostic:
    """One independently actionable neutrality failure."""

    code: str
    path: str
    message: str
    line: int | None = None

    def as_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "path": self.path,
            "message": self.message,
        }
        if self.line is not None:
            result["line"] = self.line
        return result


@dataclass(frozen=True)
class NeutralityResult:
    """The complete, machine-readable result of one neutrality scan."""

    valid: bool
    diagnostics: tuple[NeutralityDiagnostic, ...]
    scopes: dict[str, list[str]]

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "family": "product-source-neutrality",
            "valid": self.valid,
            "scopes": self.scopes,
            "diagnostics": [item.as_dict() for item in self.diagnostics],
        }
