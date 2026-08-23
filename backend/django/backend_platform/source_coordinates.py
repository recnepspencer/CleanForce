"""Non-semantic source coordinates for compiler diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from inspect import currentframe
from pathlib import Path
from types import FrameType


@dataclass(frozen=True, slots=True, order=True)
class SourceCoordinate:
    path: str
    line: int
    column: int = 1

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}:{self.column}"


def capture_source_coordinate() -> SourceCoordinate | None:
    """Capture the declaration caller without making it semantic identity."""

    frame = currentframe()
    try:
        candidate = frame.f_back if frame is not None else None
        while candidate is not None:
            if _is_declaration_frame(candidate):
                return SourceCoordinate(
                    _normalized_path(candidate.f_code.co_filename),
                    candidate.f_lineno,
                )
            candidate = candidate.f_back
    finally:
        del frame
    return None


def _is_declaration_frame(frame: FrameType) -> bool:
    filename = frame.f_code.co_filename.replace("\\", "/")
    if filename == "<string>" or filename.endswith(("dataclasses.py", "source_coordinates.py")):
        return False
    return not any(
        filename.endswith(suffix)
        for suffix in (
            "/backend_platform/application/contributions.py",
            "/backend_platform/application/definitions.py",
            "/backend_platform/http/definitions.py",
            "/backend_platform/operations/definitions.py",
        )
    )


def _normalized_path(filename: str) -> str:
    path = Path(filename)
    try:
        path = path.resolve()
    except OSError:
        return path.as_posix()
    for parent in (path.parent, *path.parents):
        if (parent / ".git").exists():
            return path.relative_to(parent).as_posix()
    try:
        return path.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


__all__ = ["SourceCoordinate", "capture_source_coordinate"]
