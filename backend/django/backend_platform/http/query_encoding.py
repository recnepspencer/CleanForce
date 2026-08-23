"""One exact query-string plan shared by binding, OpenAPI, and clients."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum, StrEnum
from types import UnionType
from typing import Annotated, Union, get_args, get_origin
from uuid import UUID

from pydantic import BaseModel, ValidationError
from pydantic.fields import FieldInfo

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.contracts import wire_name
from backend_platform.http.request_errors import RequestBindingError
from backend_platform.source_coordinates import SourceCoordinate

MAX_QUERY_VALUES = 256
MAX_QUERY_VALUE_BYTES = 8192
_SCALARS = (str, int, float, bool, UUID, date, datetime, time, Decimal)
_COLLECTIONS = {list, tuple, set, frozenset}


class QueryValueKind(StrEnum):
    SCALAR = "scalar"
    REPEATED = "repeated"
    OBJECT = "object"


@dataclass(frozen=True, slots=True)
class QueryMemberPlan:
    field_name: str
    wire_name: str
    kind: QueryValueKind


@dataclass(frozen=True, slots=True)
class QueryFieldPlan:
    field_name: str
    wire_name: str
    kind: QueryValueKind
    members: tuple[QueryMemberPlan, ...] = ()
    nested_contract: type[BaseModel] | None = None


@dataclass(frozen=True, slots=True)
class CompiledQueryPlan:
    contract: type[BaseModel]
    fields: tuple[QueryFieldPlan, ...]
    max_values: int = MAX_QUERY_VALUES
    max_value_bytes: int = MAX_QUERY_VALUE_BYTES

    def identity(self) -> tuple[object, ...]:
        return (
            self.max_values,
            self.max_value_bytes,
            tuple(
                (
                    field.field_name,
                    field.wire_name,
                    field.kind.value,
                    (
                        f"{field.nested_contract.__module__}.{field.nested_contract.__qualname__}"
                        if field.nested_contract is not None
                        else None
                    ),
                    tuple(
                        (member.field_name, member.wire_name, member.kind.value)
                        for member in field.members
                    ),
                )
                for field in self.fields
            ),
        )


def compile_query_plan(
    contract: type[BaseModel],
    location: str,
    source: SourceCoordinate | None = None,
) -> tuple[CompiledQueryPlan | None, tuple[CompilationDiagnostic, ...]]:
    fields: list[QueryFieldPlan] = []
    diagnostics: list[CompilationDiagnostic] = []
    for field_name, field in contract.model_fields.items():
        name = wire_name(field_name, field)
        try:
            kind, nested = _classify_field(field, nested=False)
        except TypeError as error:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.query_type_unsupported",
                    location,
                    f"{name}: {error}",
                    source,
                    "use scalars, repeated scalars, or one nested query contract",
                )
            )
            continue
        members = tuple(
            QueryMemberPlan(
                nested_name,
                wire_name(nested_name, nested_field),
                _classify_field(nested_field, nested=True)[0],
            )
            for nested_name, nested_field in (
                nested.model_fields.items() if nested is not None else ()
            )
        )
        fields.append(QueryFieldPlan(field_name, name, kind, members, nested))
    if diagnostics:
        return None, tuple(diagnostics)
    return CompiledQueryPlan(contract, tuple(fields)), ()


def decode_query(
    plan: CompiledQueryPlan,
    entries: tuple[tuple[str, tuple[str, ...]], ...],
) -> BaseModel:
    total = sum(len(values) for _, values in entries)
    if total > plan.max_values:
        raise RequestBindingError("query contains too many values")
    raw = {name: values for name, values in entries}
    known = _known_names(plan)
    unknown = set(raw) - known
    if unknown:
        raise RequestBindingError(f"unknown query fields: {sorted(unknown)!r}")
    payload: dict[str, object] = {}
    for field in plan.fields:
        if field.kind is QueryValueKind.OBJECT:
            nested = _decode_object(field, raw, plan.max_value_bytes)
            if nested:
                payload[field.wire_name] = nested
            continue
        values = raw.get(field.wire_name)
        if values is not None:
            payload[field.wire_name] = _decode_values(field.kind, values, plan.max_value_bytes)
    try:
        return plan.contract.model_validate(payload)
    except ValidationError as error:
        raise RequestBindingError("query does not satisfy its contract") from error


def _decode_object(
    field: QueryFieldPlan,
    raw: dict[str, tuple[str, ...]],
    max_value_bytes: int,
) -> dict[str, object]:
    nested: dict[str, object] = {}
    for member in field.members:
        name = f"{field.wire_name}[{member.wire_name}]"
        values = raw.get(name)
        if values is not None:
            nested[member.wire_name] = _decode_values(member.kind, values, max_value_bytes)
    return nested


def _decode_values(
    kind: QueryValueKind,
    values: tuple[str, ...],
    max_value_bytes: int,
) -> object:
    if any(len(value.encode("utf-8")) > max_value_bytes for value in values):
        raise RequestBindingError("query value exceeds the compiled byte bound")
    if kind is QueryValueKind.REPEATED:
        return values
    if len(values) != 1:
        raise RequestBindingError("scalar query fields accept exactly one value")
    return values[0]


def _known_names(plan: CompiledQueryPlan) -> set[str]:
    names: set[str] = set()
    for field in plan.fields:
        if field.kind is QueryValueKind.OBJECT:
            names.update(f"{field.wire_name}[{member.wire_name}]" for member in field.members)
        else:
            names.add(field.wire_name)
    return names


def _classify(
    annotation: object,
    *,
    nested: bool,
) -> tuple[QueryValueKind, type[BaseModel] | None]:
    resolved = _strip_optional(annotation)
    if _is_scalar(resolved):
        return QueryValueKind.SCALAR, None
    origin = get_origin(resolved)
    arguments = get_args(resolved)
    if (
        origin in _COLLECTIONS
        and arguments
        and _is_scalar(arguments[0])
        and (len(arguments) == 1 or arguments[1:] == (Ellipsis,))
    ):
        return QueryValueKind.REPEATED, None
    if isinstance(resolved, type) and issubclass(resolved, BaseModel):
        if nested:
            raise TypeError("query objects may be nested only one level")
        for field in resolved.model_fields.values():
            member_kind, member_model = _classify_field(field, nested=True)
            if member_model is not None or member_kind is QueryValueKind.OBJECT:
                raise TypeError("nested query members must be scalar or repeated scalar")
        if not any(
            _classify_field(field, nested=True)[0] is QueryValueKind.SCALAR
            and not _is_optional_annotation(field.annotation)
            for field in resolved.model_fields.values()
        ):
            raise TypeError("nested query objects require one non-nullable scalar presence field")
        return QueryValueKind.OBJECT, resolved
    raise TypeError(f"no exact query encoding for {annotation!r}")


def _classify_field(
    field: FieldInfo,
    *,
    nested: bool,
) -> tuple[QueryValueKind, type[BaseModel] | None]:
    if _is_optional_annotation(field.annotation) and (
        field.is_required() or field.default is not None
    ):
        raise TypeError("nullable query fields require an omitted default of None")
    kind, model = _classify(field.annotation, nested=nested)
    if kind is QueryValueKind.REPEATED:
        default = field.get_default(call_default_factory=True)
        if field.is_required() or default not in ((), [], set(), frozenset()):
            raise TypeError("repeated query fields require an empty collection default")
    return kind, model


def _strip_optional(annotation: object) -> object:
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if origin is Annotated and arguments:
        return _strip_optional(arguments[0])
    if origin in {Union, UnionType} and type(None) in arguments and len(arguments) == 2:
        return next(item for item in arguments if item is not type(None))
    return annotation


def _is_optional_annotation(annotation: object) -> bool:
    origin = get_origin(annotation)
    arguments = get_args(annotation)
    if origin is Annotated and arguments:
        return _is_optional_annotation(arguments[0])
    return origin in {Union, UnionType} and type(None) in arguments


def _is_scalar(annotation: object) -> bool:
    return any(annotation is scalar for scalar in _SCALARS) or (
        isinstance(annotation, type) and issubclass(annotation, Enum)
    )


__all__ = [
    "CompiledQueryPlan",
    "QueryFieldPlan",
    "QueryMemberPlan",
    "QueryValueKind",
    "compile_query_plan",
    "decode_query",
]
