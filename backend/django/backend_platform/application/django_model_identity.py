"""Deterministic schema identity for first-party Django model providers."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import cast

ExecutableValue = Callable[[object, frozenset[int]], object]


def django_model_identity(
    model: type[object],
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> tuple[object, ...] | None:
    meta = getattr(model, "_meta", None)
    fields = getattr(meta, "concrete_fields", None)
    if meta is None or not isinstance(fields, Iterable):
        return None
    concrete_fields = cast(Iterable[object], fields)
    constraints = cast(Iterable[object], getattr(meta, "constraints", ()))
    indexes = cast(Iterable[object], getattr(meta, "indexes", ()))
    unique_together = cast(Iterable[Iterable[str]], getattr(meta, "unique_together", ()))
    return (
        "django_model",
        getattr(meta, "label_lower", ""),
        getattr(meta, "db_table", ""),
        tuple(_field_identity(field, active, executable_value) for field in concrete_fields),
        tuple(_deconstruct(item, active, executable_value) for item in constraints),
        tuple(_deconstruct(item, active, executable_value) for item in indexes),
        tuple(sorted(tuple(item) for item in unique_together)),
    )


def _field_identity(
    field: object,
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> tuple[object, ...]:
    related = getattr(getattr(field, "remote_field", None), "model", None)
    related_meta = getattr(related, "_meta", None)
    return (
        _deconstruct(field, active, executable_value),
        getattr(related_meta, "label_lower", None),
        _on_delete_identity(field),
    )


def _on_delete_identity(field: object) -> str | None:
    value = getattr(getattr(field, "remote_field", None), "on_delete", None)
    if value is None:
        return None
    module = getattr(value, "__module__", type(value).__module__)
    name = getattr(value, "__qualname__", type(value).__qualname__)
    return f"{module}.{name}"


def _deconstruct(
    value: object,
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> tuple[object, ...]:
    deconstruct = getattr(value, "deconstruct", None)
    if not callable(deconstruct):
        return type(value).__module__, type(value).__qualname__
    parts = cast(Iterable[object], deconstruct())
    return tuple(_literal(part, active, executable_value) for part in parts)


def _literal(
    value: object,
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> object:
    if value is None or isinstance(value, (bool, int, float, str, bytes)):
        return value
    if isinstance(value, (tuple, list)):
        sequence = cast(Sequence[object], value)
        return tuple(_literal(item, active, executable_value) for item in sequence)
    if isinstance(value, dict):
        mapping = cast(Mapping[object, object], value)
        return tuple(
            sorted(
                (str(key), _literal(item, active, executable_value))
                for key, item in mapping.items()
            )
        )
    if callable(value):
        return executable_value(value, active)
    module = getattr(value, "__module__", type(value).__module__)
    name = getattr(value, "__qualname__", type(value).__qualname__)
    return "symbol", module, name


__all__ = ["django_model_identity"]
