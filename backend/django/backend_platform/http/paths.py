"""Pure HTTP path-template rules shared by compilation and generation."""

from __future__ import annotations


def path_parameters(path: str) -> set[str]:
    return {
        part[1:-1].split(":")[-1]
        for part in path.split("/")
        if part.startswith("{") and part.endswith("}")
    }


def normalize_path(path: str) -> str:
    stripped = path.strip()
    return stripped if stripped.startswith("/") else f"/{stripped}"


__all__ = ["normalize_path", "path_parameters"]
