"""Canonical Python annotation identities used by executable semantics."""

from __future__ import annotations

from typing import Any, ForwardRef, TypeVar, get_args, get_origin

from backend_platform.application.executable_values import (
    ExecutableSemanticsInvalid,
    canonical_literal,
    type_id,
)


def annotation_identity(value: object) -> object:
    if value is None:
        return "none"
    if value is Any:
        return "typing", "Any"
    if isinstance(value, str):
        return "forward", value
    if isinstance(value, ForwardRef):
        return "forward", value.__forward_arg__
    if isinstance(value, TypeVar):
        return (
            "typevar",
            value.__name__,
            tuple(annotation_identity(item) for item in value.__constraints__),
            annotation_identity(value.__bound__) if value.__bound__ is not None else None,
        )
    if isinstance(value, type):
        return "type", type_id(value)
    origin = get_origin(value)
    if origin is not None:
        return (
            "generic",
            annotation_identity(origin),
            tuple(annotation_identity(item) for item in get_args(value)),
        )
    module = getattr(value, "__module__", None)
    qualname = (
        getattr(value, "__qualname__", None)
        or getattr(value, "__name__", None)
        or getattr(value, "_name", None)
    )
    if isinstance(module, str) and isinstance(qualname, str):
        return "symbol", module, qualname
    try:
        return "literal", canonical_literal(value)
    except ExecutableSemanticsInvalid as error:
        raise ExecutableSemanticsInvalid(
            f"annotation semantics cannot contain {type(value).__name__}"
        ) from error


def annotations_identity(values: dict[str, object]) -> tuple[tuple[str, object], ...]:
    return tuple(sorted((name, annotation_identity(value)) for name, value in values.items()))


__all__ = ["annotation_identity", "annotations_identity"]
