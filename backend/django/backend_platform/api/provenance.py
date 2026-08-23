from __future__ import annotations

import inspect
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DeclarationSource:
    file_path: str
    line_number: int


def capture_declaration_source(*, skip: int = 1) -> DeclarationSource:
    frame = inspect.currentframe()
    caller = frame
    for _ in range(skip + 1):
        caller = caller.f_back if caller is not None else None
    if caller is None:
        return DeclarationSource(file_path="<unknown>", line_number=0)
    return DeclarationSource(
        file_path=caller.f_code.co_filename,
        line_number=caller.f_lineno,
    )


__all__ = ["DeclarationSource", "capture_declaration_source"]
