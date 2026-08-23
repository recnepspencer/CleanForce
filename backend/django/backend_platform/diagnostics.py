"""The verdict primitive every compiling unit reports through.

This lives above `backend_platform.compiler` rather than inside it. Domain
kernels — authorization, persistence, dependencies, http — each emit
diagnostics, and importing them from the compiler package would make those
units depend on the facade that composes them. That inversion is not
theoretical: `compiler/__init__` imports `compiler.operations`, which imports
`authorization.compiler`, so importing the authorization kernel first raised
a circular ImportError. The cycle was invisible only because every import path
happened to reach the facade first.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend_platform.source_coordinates import SourceCoordinate


@dataclass(frozen=True, slots=True)
class CompilationDiagnostic:
    code: str
    location: str
    message: str
    source: SourceCoordinate | None = None
    correction: str | None = None

    def render(self) -> str:
        location = self.source.location if self.source is not None else self.location
        correction = f" Repair: {self.correction}" if self.correction else ""
        return f"{location} [{self.code}] {self.message}{correction}"

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, CompilationDiagnostic):
            return NotImplemented
        return self.sort_key < other.sort_key

    @property
    def sort_key(self) -> tuple[object, ...]:
        source = self.source or SourceCoordinate("", 0, 0)
        return (
            self.code,
            self.location,
            source.path,
            source.line,
            source.column,
            self.message,
            self.correction or "",
        )


class ApplicationCompilationError(ValueError):
    def __init__(self, diagnostics: tuple[CompilationDiagnostic, ...]) -> None:
        ordered = tuple(sorted(diagnostics))
        self.diagnostics = ordered
        summary = "; ".join(item.render() for item in ordered)
        super().__init__(summary)


def fail_if_diagnostics(diagnostics: list[CompilationDiagnostic]) -> None:
    if diagnostics:
        raise ApplicationCompilationError(tuple(diagnostics))
