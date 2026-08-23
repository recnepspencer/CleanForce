"""Canonical JSON encoding for semantic application manifests."""

from __future__ import annotations

from dataclasses import asdict, is_dataclass
from enum import Enum

from backend_platform.compiler.callable_identity import callable_identity


def manifest_json_value(value: object) -> object:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, type):
        return {"type": _type_id(value)}
    if callable(value):
        return {"callable": callable_identity(value)}
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    raise TypeError(f"application manifest contains unsupported value {type(value).__name__}")


def _type_id(value: type[object]) -> str:
    return f"{value.__module__}.{value.__qualname__}"


__all__ = ["manifest_json_value"]
