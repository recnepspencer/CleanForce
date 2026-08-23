"""Stable identity for a contract's interface rather than its implementation."""

from __future__ import annotations

import inspect
from dataclasses import MISSING, fields, is_dataclass
from functools import cache
from types import FunctionType
from typing import cast

from pydantic import BaseModel

from backend_platform.application.executable_semantics import (
    annotation_identity,
    canonical_literal,
)
from backend_platform.compiler.callable_identity import callable_identity


@cache
def contract_identity(value: type[object]) -> tuple[object, ...]:
    """Identify one immutable contract class without traversing provider code.

    Application identity is still rebuilt at every admission boundary. Contract
    classes are executable code identity, however, and a production process
    cannot lawfully mutate their Pydantic schema or declared interface after
    compilation. Memoizing this projection prevents one shared contract from
    rebuilding the same recursive JSON schema for every operation and proof.
    """

    schema: object | None = None
    if issubclass(value, BaseModel):
        schema = value.model_json_schema()
    return (
        _type_id(value),
        schema,
        _declared_fields(value),
        _declared_methods(value),
    )


def _declared_fields(value: type[object]) -> tuple[object, ...]:
    if is_dataclass(value):
        return tuple(
            (
                item.name,
                annotation_identity(item.type),
                item.init,
                item.kw_only,
                _default_identity(item.default),
                _factory_identity(item.default_factory),
            )
            for item in fields(value)
        )
    annotations = cast(dict[str, object], value.__dict__.get("__annotations__", {}))
    return tuple(
        (
            name,
            annotation_identity(annotation),
            _default_identity(value.__dict__.get(name, MISSING)),
        )
        for name, annotation in sorted(annotations.items())
    )


def _declared_methods(value: type[object]) -> tuple[object, ...]:
    methods: list[tuple[str, object, object]] = []
    for name, member in sorted(value.__dict__.items()):
        if name.startswith("__") and name.endswith("__"):
            continue
        function = _contract_function(member)
        if function is not None:
            methods.append(
                (
                    name,
                    _signature_identity(function),
                    callable_identity(function),
                )
            )
    return tuple(methods)


def _contract_function(member: object) -> FunctionType | None:
    if isinstance(member, FunctionType):
        return member
    if isinstance(member, (staticmethod, classmethod)):
        function = object.__getattribute__(cast(object, member), "__func__")
        return function if isinstance(function, FunctionType) else None
    return None


def _signature_identity(function: FunctionType) -> tuple[object, ...]:
    declared = inspect.signature(function, eval_str=False)
    return (
        tuple(
            (
                parameter.name,
                parameter.kind.value,
                _annotation_or_missing(parameter.annotation),
                _default_identity(parameter.default),
            )
            for parameter in declared.parameters.values()
        ),
        _annotation_or_missing(declared.return_annotation),
    )


def _annotation_or_missing(value: object) -> object:
    if value is inspect.Signature.empty:
        return "missing"
    return annotation_identity(value)


def _default_identity(value: object) -> object:
    if value is MISSING or value is inspect.Signature.empty:
        return "missing"
    return canonical_literal(value)


def _factory_identity(value: object) -> object:
    if value is MISSING:
        return "missing"
    return callable_identity(value)


def _type_id(value: type[object]) -> str:
    return f"{value.__module__}.{value.__qualname__}"


__all__ = ["contract_identity"]
