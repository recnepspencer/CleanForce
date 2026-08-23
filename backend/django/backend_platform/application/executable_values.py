"""Canonical scalar, container, and bytecode identities for provider code."""

from __future__ import annotations

import hashlib
import math
from datetime import datetime
from enum import Enum
from re import Pattern
from types import CodeType
from typing import cast
from uuid import UUID


class ExecutableSemanticsInvalid(TypeError):
    pass


def code_identity(code: CodeType) -> str:
    semantic = (
        code.co_argcount,
        code.co_posonlyargcount,
        code.co_kwonlyargcount,
        code.co_flags,
        code.co_code.hex(),
        canonical_code_constants(code.co_consts),
        code.co_names,
        code.co_varnames,
        code.co_freevars,
        code.co_cellvars,
        code.co_exceptiontable.hex(),
    )
    return hashlib.sha256(repr(semantic).encode("utf-8")).hexdigest()


def canonical_code_constants(values: tuple[object, ...]) -> tuple[object, ...]:
    return tuple(canonical_code_constant(value) for value in values)


def canonical_code_constant(value: object) -> object:
    if isinstance(value, CodeType):
        return "code", code_identity(value)
    return canonical_literal(value)


def canonical_literal(value: object) -> object:
    return _canonical_literal(value, frozenset())


def _canonical_literal(value: object, active: frozenset[int]) -> object:
    if value is NotImplemented:
        return ("not_implemented",)
    if value is Ellipsis:
        return ("ellipsis",)
    if value is None:
        return ("none",)
    if isinstance(value, bool):
        return "bool", value
    if isinstance(value, int):
        return "int", value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ExecutableSemanticsInvalid("executable values must be finite")
        return "float", value.hex()
    if isinstance(value, complex):
        if not math.isfinite(value.real) or not math.isfinite(value.imag):
            raise ExecutableSemanticsInvalid("executable values must be finite")
        return "complex", value.real.hex(), value.imag.hex()
    if isinstance(value, str):
        return "str", value
    if isinstance(value, bytes):
        return "bytes", value.hex()
    if isinstance(value, UUID):
        return "uuid", value.hex
    if isinstance(value, datetime):
        return "datetime", value.isoformat(), value.fold
    if isinstance(value, Pattern):
        regex = cast(Pattern[str] | Pattern[bytes], value)
        return "regex", _canonical_literal(regex.pattern, active), regex.flags
    if isinstance(value, Enum):
        return "enum", type_id(type(value)), _canonical_literal(value.value, active)
    if isinstance(value, type):
        return "type", type_id(value)
    if hasattr(value, "__dataclass_fields__") and not isinstance(value, type):
        nested = nested_active(value, active)
        field_names = tuple(cast(dict[str, object], value.__dataclass_fields__))
        return (
            "dataclass",
            type_id(type(value)),
            tuple((name, _canonical_literal(getattr(value, name), nested)) for name in field_names),
        )
    if isinstance(value, tuple):
        members = cast(tuple[object, ...], value)
        nested = nested_active(members, active)
        return "tuple", tuple(_canonical_literal(member, nested) for member in members)
    if isinstance(value, frozenset):
        values = cast(frozenset[object], value)
        nested = nested_active(values, active)
        members = tuple(_canonical_literal(member, nested) for member in values)
        return "frozenset", tuple(sorted(members, key=repr))
    raise ExecutableSemanticsInvalid(f"executable semantics cannot contain {type(value).__name__}")


def nested_active(value: object, active: frozenset[int]) -> frozenset[int]:
    if id(value) in active:
        raise ExecutableSemanticsInvalid("executable semantics cannot contain cycles")
    return active | {id(value)}


def type_id(value: type[object]) -> str:
    return f"{value.__module__}.{value.__qualname__}"


__all__ = [
    "ExecutableSemanticsInvalid",
    "canonical_code_constant",
    "canonical_code_constants",
    "canonical_literal",
    "code_identity",
    "nested_active",
    "type_id",
]
