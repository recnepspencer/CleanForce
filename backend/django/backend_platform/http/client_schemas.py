"""Emit Effect Schemas for every contract that crosses the wire.

Interfaces describe the wire shape to the type checker; schemas prove it at
runtime — in both directions. Response contracts are decoded; request
contracts are encoded before the request is built, so a bad input fails
locally instead of costing a server round-trip, and transformed scalars
(Date, BigDecimal) serialize through the same schema that decoded them.
Which contracts participate is decided by `client_contracts`.

Wire scalars are transformations, not strings: `datetime` decodes to a real
`Date`, `Decimal` to `BigDecimal` (pydantic serializes it as a string — a
plain number spelling would corrupt precision), `UUID` to a pattern-checked
string, and `int` to `Schema.Int`. Pydantic field constraints (annotated_types
Ge/Gt/Le/Lt/MultipleOf/MinLen/MaxLen and `pattern`) are translated to Schema
filters so the client refuses exactly what the server would refuse; metadata
without a wire meaning is ignored. `Annotated[str, EntityId("note")]` fields
emit branded schemas so ids of different entities cannot cross.

Every contract schema also gets a Standard Schema v1 export
(`{Name}Standard`) so form libraries and other Standard Schema consumers can
validate against the same contract without depending on Effect directly.

Emission is deterministic and topologically ordered so every schema constant
is defined before it is referenced. Recursive contracts are refused with a
diagnostic rather than emitted through suspensions the type checker cannot
verify against the generated interfaces.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from types import UnionType
from typing import Annotated, Literal, Union, get_args, get_origin
from uuid import UUID

import annotated_types
from pydantic import BaseModel, JsonValue
from pydantic.fields import FieldInfo

from backend_platform.diagnostics import CompilationDiagnostic
from backend_platform.http.client import (
    _IDENTIFIER,
    UnsupportedClientType,
    brand_name,
    entity_brand,
    field_brand,
)
from backend_platform.http.contracts import EntityId, wire_name

_SCALAR_SCHEMAS: dict[object, str] = {
    str: "Schema.String",
    int: "Schema.Int",
    float: "Schema.Number",
    bool: "Schema.Boolean",
}

# Python `re` constructs a JavaScript RegExp cannot express. A pattern using
# one is refused loudly: silently dropping it would let the client accept
# values the server rejects, and emitting it would throw at module load.
_JS_INCOMPATIBLE_REGEX = (
    "(?P",
    "(?#",
    "\\A",
    "\\Z",
    "(?i",
    "(?s",
    "(?m",
    "(?x",
    "(?a",
    "(?L",
    "(?u",
)

JSON_VALUE_SCHEMA_LINES = (
    "export const CompiledJsonValueSchema: Schema.Schema<CompiledJsonValue> = Schema.Union(",
    "  Schema.Null,",
    "  Schema.Boolean,",
    "  Schema.Number,",
    "  Schema.String,",
    "  Schema.Array(Schema.suspend(() => CompiledJsonValueSchema)),",
    "  Schema.Record({ key: Schema.String, value: Schema.suspend(() => CompiledJsonValueSchema) }),",
    ");",
)


def effect_schema_lines(
    contracts: tuple[type[BaseModel], ...],
    diagnostics: list[CompilationDiagnostic],
) -> list[str]:
    ordered = _topological_order(contracts, diagnostics)
    lines = _brand_lines(contracts, diagnostics)
    for contract in ordered:
        lines.extend(_schema_lines(contract, diagnostics))
        lines.append(
            f"export const {contract.__name__}Standard = Schema.standardSchemaV1({contract.__name__}Schema);"
        )
        lines.append("")
    return lines


def _brand_lines(
    contracts: tuple[type[BaseModel], ...],
    diagnostics: list[CompilationDiagnostic],
) -> list[str]:
    """One shared branded schema per EntityId entity, before any struct uses it."""

    brands: dict[str, str] = {}

    def admit(marker: EntityId, location: str) -> None:
        try:
            brands.setdefault(brand_name(marker.entity), marker.entity)
        except UnsupportedClientType as error:
            diagnostics.append(
                CompilationDiagnostic("http.client_type_unsupported", location, str(error))
            )

    def collect(annotation: object, location: str) -> None:
        origin = get_origin(annotation)
        if origin is Annotated:
            for marker in get_args(annotation)[1:]:
                if isinstance(marker, EntityId):
                    admit(marker, location)
        for argument in get_args(annotation) if origin is not None else ():
            collect(argument, location)

    for contract in contracts:
        for field_name, field in contract.model_fields.items():
            location = f"{contract.__name__}.{field_name}"
            # Pydantic hoists a top-level Annotated marker into field metadata.
            for marker in field.metadata:
                if isinstance(marker, EntityId):
                    admit(marker, location)
            collect(field.annotation, location)

    contract_names = {contract.__name__ for contract in contracts}
    lines: list[str] = []
    for brand in sorted(brands):
        if brand in contract_names:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_schema_name_collision",
                    brand,
                    f"EntityId brand {brand!r} collides with a contract name",
                )
            )
            continue
        lines.append(f'export const {brand}Schema = Schema.String.pipe(Schema.brand("{brand}"));')
        lines.append(f"export type {brand} = typeof {brand}Schema.Type;")
    if lines:
        lines.append("")
    return lines


def _topological_order(
    contracts: tuple[type[BaseModel], ...],
    diagnostics: list[CompilationDiagnostic],
) -> tuple[type[BaseModel], ...]:
    admitted = {contract: contract for contract in contracts}
    ordered: list[type[BaseModel]] = []
    visiting: set[type[BaseModel]] = set()
    finished: set[type[BaseModel]] = set()

    def visit(contract: type[BaseModel]) -> None:
        if contract in finished:
            return
        if contract in visiting:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.client_schema_cycle",
                    contract.__name__,
                    "recursive contracts cannot be decoded by generated schemas",
                    correction="flatten the recursive reference into an identifier field",
                )
            )
            return
        visiting.add(contract)
        for dependency in sorted(_model_references(contract), key=lambda item: item.__name__):
            if dependency in admitted:
                visit(dependency)
        visiting.discard(contract)
        finished.add(contract)
        ordered.append(contract)

    for contract in contracts:
        visit(contract)
    return tuple(ordered)


def _model_references(contract: type[BaseModel]) -> set[type[BaseModel]]:
    references: set[type[BaseModel]] = set()

    def collect(annotation: object) -> None:
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            references.add(annotation)
            return
        origin = get_origin(annotation)
        for argument in get_args(annotation) if origin is not None else ():
            collect(argument)

    for field in contract.model_fields.values():
        collect(field.annotation)
    return references


def _schema_lines(
    contract: type[BaseModel],
    diagnostics: list[CompilationDiagnostic],
) -> list[str]:
    annotations = _identifier_annotations(contract)
    if getattr(contract, "__pydantic_root_model__", False):
        root = contract.model_fields["root"]
        rendered = _render_or_diagnose(
            root.annotation, root, f"{contract.__name__}.root", diagnostics
        )
        return [f"export const {contract.__name__}Schema = {rendered}{annotations};"]
    lines = [f"export const {contract.__name__}Schema = Schema.Struct({{"]
    for field_name, field in contract.model_fields.items():
        name = wire_name(field_name, field)
        rendered = _render_or_diagnose(
            field.annotation, field, f"{contract.__name__}.{name}", diagnostics
        )
        if not field.is_required():
            rendered = f"Schema.optional({rendered})"
        property_name = name if _IDENTIFIER.fullmatch(name) else json.dumps(name)
        lines.append(f"  {property_name}: {rendered},")
    lines.append(f"}}){annotations};")
    return lines


def _identifier_annotations(contract: type[BaseModel]) -> str:
    """Identifier (and docstring description) annotations for decode errors."""

    entries = [f"identifier: {json.dumps(contract.__name__)}"]
    docstring = (contract.__doc__ or "").strip()
    if docstring:
        entries.append(f"description: {json.dumps(docstring)}")
    return f".annotations({{ {', '.join(entries)} }})"


def _render_or_diagnose(
    annotation: object,
    field: FieldInfo | None,
    location: str,
    diagnostics: list[CompilationDiagnostic],
) -> str:
    try:
        if field is not None:
            brand = field_brand(annotation, tuple(field.metadata))
            rendered = (
                f"{brand}Schema" if brand is not None else effect_schema_expression(annotation)
            )
            filters = _filter_expressions(tuple(field.metadata), annotation)
            if filters:
                rendered = f"{rendered}.pipe({', '.join(filters)})"
            if field.description:
                rendered = (
                    f"{rendered}.annotations({{ description: {json.dumps(field.description)} }})"
                )
        else:
            rendered = effect_schema_expression(annotation)
        return rendered
    except UnsupportedClientType as error:
        diagnostics.append(
            CompilationDiagnostic(
                "http.client_type_unsupported",
                location,
                str(error),
            )
        )
        return "Schema.Never"


def effect_schema_expression(annotation: object) -> str:
    if annotation is JsonValue:
        return "CompiledJsonValueSchema"
    if annotation in _SCALAR_SCHEMAS:
        return _SCALAR_SCHEMAS[annotation]
    if annotation is type(None):
        return "Schema.Null"
    if annotation is datetime:
        return "Schema.Date"
    if annotation is UUID:
        return "Schema.UUID"
    if annotation is date or annotation is time:
        return "Schema.String"
    if annotation is Decimal:
        return "Schema.BigDecimal"
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        members = ", ".join(_schema_literal(member.value) for member in annotation)
        return f"Schema.Literal({members})"
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return f"{annotation.__name__}Schema"
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is Annotated and args:
        brand = entity_brand(annotation)
        if brand is not None:
            return f"{brand}Schema"
        rendered = effect_schema_expression(args[0])
        filters = _filter_expressions(args[1:], args[0])
        return f"{rendered}.pipe({', '.join(filters)})" if filters else rendered
    if origin is Literal and args:
        members = ", ".join(_schema_literal(item) for item in args)
        return f"Schema.Literal({members})"
    if origin in {Union, UnionType} and args:
        members = ", ".join(sorted({effect_schema_expression(item) for item in args}))
        return f"Schema.Union({members})"
    if origin in {list, tuple, set, frozenset} and args:
        return f"Schema.Array({effect_schema_expression(args[0])})"
    if origin is dict and len(args) == 2:
        key = effect_schema_expression(args[0])
        value = effect_schema_expression(args[1])
        return f"Schema.Record({{ key: {key}, value: {value} }})"
    raise UnsupportedClientType(f"no Effect Schema spelling for {annotation!r}")


def _filter_expressions(metadata: tuple[object, ...], base: object) -> list[str]:
    """Translate pydantic/annotated_types constraints into Schema filters.

    Constraints the wire cares about become filters; anything else in the
    metadata (Strict, defaults machinery, unknown markers) is skipped — the
    server still enforces it, the client is merely no stricter.
    """

    expanded: list[object] = []
    for item in metadata:
        if isinstance(item, FieldInfo):
            expanded.extend(item.metadata)
        elif isinstance(item, annotated_types.GroupedMetadata):
            expanded.extend(item)
        else:
            expanded.append(item)

    sequence = get_origin(base) in {list, tuple, set, frozenset}
    filters: list[str] = []
    for item in expanded:
        if isinstance(item, annotated_types.Ge):
            filters.append(f"Schema.greaterThanOrEqualTo({_bound(item.ge, base)})")
        elif isinstance(item, annotated_types.Gt):
            filters.append(f"Schema.greaterThan({_bound(item.gt, base)})")
        elif isinstance(item, annotated_types.Le):
            filters.append(f"Schema.lessThanOrEqualTo({_bound(item.le, base)})")
        elif isinstance(item, annotated_types.Lt):
            filters.append(f"Schema.lessThan({_bound(item.lt, base)})")
        elif isinstance(item, annotated_types.MultipleOf):
            filters.append(f"Schema.multipleOf({_bound(item.multiple_of, base)})")
        elif isinstance(item, annotated_types.MinLen):
            kind = "minItems" if sequence else "minLength"
            filters.append(f"Schema.{kind}({item.min_length})")
        elif isinstance(item, annotated_types.MaxLen):
            kind = "maxItems" if sequence else "maxLength"
            filters.append(f"Schema.{kind}({item.max_length})")
        else:
            pattern = getattr(item, "pattern", None)
            if isinstance(pattern, str):
                filters.append(f"Schema.pattern(new RegExp({_js_regex(pattern)}))")
    return filters


def _bound(value: object, base: object) -> str:
    if base not in {int, float}:
        raise UnsupportedClientType(
            f"numeric constraints translate only for int/float wire numbers, not {base!r}"
        )
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise UnsupportedClientType(f"no Schema filter spelling for bound {value!r}")
    return json.dumps(value, allow_nan=False)


def _js_regex(pattern: str) -> str:
    for construct in _JS_INCOMPATIBLE_REGEX:
        if construct in pattern:
            raise UnsupportedClientType(
                f"pattern {pattern!r} uses {construct!r}, which JavaScript RegExp cannot express"
            )
    return json.dumps(pattern, ensure_ascii=False)


def _schema_literal(value: object) -> str:
    if value is None or isinstance(value, (str, int, float, bool)):
        return json.dumps(value, ensure_ascii=False, allow_nan=False)
    raise UnsupportedClientType(f"no Effect Schema literal spelling for {value!r}")


__all__ = [
    "JSON_VALUE_SCHEMA_LINES",
    "effect_schema_expression",
    "effect_schema_lines",
]
