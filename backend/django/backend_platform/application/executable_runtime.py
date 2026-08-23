"""Stable identities for runtime handles and implementation helpers."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from dataclasses import dataclass
from types import FunctionType
from typing import cast

from backend_platform.application.executable_values import nested_active, type_id


@dataclass(frozen=True, slots=True)
class ExecutableIdentityContext:
    type_identity: Callable[[type[object], frozenset[int]], str]
    executable_value: Callable[[object, frozenset[int]], object]


def instance_state(
    value: object,
    value_type: type[object],
) -> tuple[tuple[str, object], ...]:
    values = dict(cast(dict[str, object], getattr(value, "__dict__", {})))
    for name in declared_slots(value_type):
        if hasattr(value, name):
            values[name] = getattr(value, name)
    return tuple(sorted(values.items()))


def declared_slots(value_type: type[object]) -> tuple[str, ...]:
    names: set[str] = set()
    for owner in value_type.__mro__:
        slots = owner.__dict__.get("__slots__", ())
        values = (slots,) if isinstance(slots, str) else cast(tuple[str, ...], slots)
        names.update(name for name in values if name not in {"__dict__", "__weakref__"})
    return tuple(sorted(names))


def first_party_instance_identity(
    value: object,
    value_type: type[object],
    active: frozenset[int],
    context: ExecutableIdentityContext,
) -> tuple[object, ...]:
    if id(value) in active:
        return "first_party_instance", type_id(value_type), "recursive"
    nested = nested_active(value, active)
    return (
        "first_party_instance",
        type_id(value_type),
        context.type_identity(value_type, nested),
        tuple(
            (name, context.executable_value(member, nested))
            for name, member in instance_state(value, value_type)
        ),
    )


def member_functions(member: object) -> tuple[tuple[str, FunctionType], ...]:
    if isinstance(member, FunctionType):
        return (("function", member),)
    function = getattr(member, "__func__", None)
    if isinstance(member, staticmethod) and isinstance(function, FunctionType):
        return (("staticmethod", function),)
    if isinstance(member, classmethod) and isinstance(function, FunctionType):
        return (("classmethod", function),)
    if isinstance(member, property):
        return tuple(
            (role, function)
            for role, function in (
                ("getter", member.fget),
                ("setter", member.fset),
                ("deleter", member.fdel),
            )
            if isinstance(function, FunctionType)
        )
    return ()


def is_descriptor(value: object) -> bool:
    return any(hasattr(value, name) for name in ("__get__", "__set__", "__delete__"))


def is_first_party_module(module: str) -> bool:
    return module.split(".", 1)[0] in {
        "backend_platform",
        "cleanforce_identity",
        "config",
    }


def is_framework_runtime_handle(value_type: type[object]) -> bool:
    return (value_type.__module__, value_type.__qualname__) == (
        "django.utils.connection",
        "ConnectionProxy",
    ) or value_type.__module__.startswith("django.db.backends.")


def stdlib_sentinel(value: object) -> tuple[str, str] | None:
    for name, candidate in vars(dataclasses).items():
        if name.strip("_").isupper() and value is candidate:
            return "stdlib_sentinel", f"dataclasses.{name}"
    return None


__all__ = [
    "ExecutableIdentityContext",
    "declared_slots",
    "first_party_instance_identity",
    "instance_state",
    "is_descriptor",
    "is_first_party_module",
    "is_framework_runtime_handle",
    "member_functions",
    "stdlib_sentinel",
]
