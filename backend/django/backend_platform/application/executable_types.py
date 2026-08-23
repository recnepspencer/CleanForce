"""Deterministic semantic identities for behavior-bearing Python types."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import MISSING, Field, dataclass
from enum import Enum
from types import FunctionType
from typing import cast

from backend_platform.application.django_model_identity import django_model_identity
from backend_platform.application.executable_annotations import (
    annotation_identity,
    annotations_identity,
)
from backend_platform.application.executable_runtime import (
    declared_slots,
    is_descriptor,
    member_functions,
)
from backend_platform.application.executable_values import (
    ExecutableSemanticsInvalid,
    type_id,
)


@dataclass(frozen=True, slots=True)
class TypeIdentityContext:
    executable_value: Callable[[object, frozenset[int]], object]
    function_identity: Callable[[FunctionType, frozenset[int]], tuple[object, ...]]
    is_first_party_module: Callable[[str], bool]


@dataclass(frozen=True, slots=True)
class _DeclaredTypeStructure:
    members: tuple[tuple[object, ...], ...]
    slot_names: frozenset[str]
    enum_members: frozenset[str]
    model_identity: tuple[object, ...] | None


def type_implementation_identity(
    implementation: type[object],
    active: frozenset[int],
    context: TypeIdentityContext,
) -> str:
    if id(implementation) in active:
        return hashlib.sha256(f"recursive:{type_id(implementation)}".encode()).hexdigest()
    nested = active | {id(implementation)}
    structure = _declared_type_structure(implementation, nested, context)
    members = list(structure.members)
    members.extend(_behavior_members(implementation, nested, structure, context))
    return hashlib.sha256(repr(tuple(members)).encode("utf-8")).hexdigest()


def _declared_type_structure(
    implementation: type[object],
    active: frozenset[int],
    context: TypeIdentityContext,
) -> _DeclaredTypeStructure:
    annotations = cast(
        dict[str, object],
        getattr(implementation, "__annotations__", {}),
    )
    members: list[tuple[object, ...]] = [("type_annotations", annotations_identity(annotations))]
    slot_names = frozenset(declared_slots(implementation))
    if slot_names:
        members.append(("slots", tuple(sorted(slot_names))))
    enum_members = _enum_members(implementation, active, context)
    if enum_members:
        members.append(enum_members[0])
    dataclass_members = _dataclass_members(implementation, active, context)
    if dataclass_members is not None:
        members.append(dataclass_members)
    model_identity = django_model_identity(
        implementation,
        active,
        context.executable_value,
    )
    if model_identity is not None:
        members.append(model_identity)
    return _DeclaredTypeStructure(tuple(members), slot_names, enum_members[1], model_identity)


def _enum_members(
    implementation: type[object],
    active: frozenset[int],
    context: TypeIdentityContext,
) -> tuple[tuple[object, ...], frozenset[str]]:
    if not issubclass(implementation, Enum):
        return (), frozenset()
    names = frozenset(implementation.__members__)
    identity = (
        "enum_members",
        tuple(
            (name, context.executable_value(member.value, active))
            for name, member in implementation.__members__.items()
        ),
    )
    return identity, names


def _dataclass_members(
    implementation: type[object],
    active: frozenset[int],
    context: TypeIdentityContext,
) -> tuple[object, ...] | None:
    if not hasattr(implementation, "__dataclass_fields__"):
        return None
    declared_fields = cast(
        dict[str, Field[object]],
        implementation.__dataclass_fields__,
    )
    return (
        "dataclass_fields",
        tuple(
            (
                field.name,
                annotation_identity(field.type),
                None
                if field.default is MISSING
                else context.executable_value(field.default, active),
                None
                if field.default_factory is MISSING
                else context.executable_value(field.default_factory, active),
            )
            for field in declared_fields.values()
        ),
    )


def _behavior_members(
    implementation: type[object],
    active: frozenset[int],
    structure: _DeclaredTypeStructure,
    context: TypeIdentityContext,
) -> tuple[tuple[object, ...], ...]:
    members: list[tuple[object, ...]] = []
    for owner in reversed(implementation.__mro__):
        if owner is object or not context.is_first_party_module(owner.__module__):
            continue
        owner_id = f"{owner.__module__}.{owner.__qualname__}"
        for name, member in sorted(owner.__dict__.items()):
            if _skip_member(implementation, name, member, structure):
                continue
            functions = member_functions(member)
            members.extend(
                (owner_id, name, role, context.function_identity(function, active))
                for role, function in functions
            )
            if functions:
                continue
            members.append((owner_id, name, "constant", context.executable_value(member, active)))
    return tuple(members)


def _skip_member(
    implementation: type[object],
    name: str,
    member: object,
    structure: _DeclaredTypeStructure,
) -> bool:
    if structure.enum_members and (name.startswith("_") or name in structure.enum_members):
        return True
    if structure.model_identity is not None and name == "_meta":
        return True
    if member_functions(member):
        return False
    if name.startswith("__") or name == "_abc_impl":
        return True
    if not is_descriptor(member):
        return False
    if (
        name in structure.slot_names
        or structure.model_identity is not None
        or hasattr(implementation, "__dataclass_fields__")
    ):
        return True
    raise ExecutableSemanticsInvalid(
        f"provider type member {type_id(implementation)}.{name} is an unclassified descriptor"
    )


__all__ = ["TypeIdentityContext", "type_implementation_identity"]
