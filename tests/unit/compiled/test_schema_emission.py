"""The emitted Effect Schemas carry transformations, constraints, and brands."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from backend_platform.http.client import typescript_type
from backend_platform.http.client_schemas import (
    effect_schema_expression,
    effect_schema_lines,
)
from backend_platform.http.contracts import EntityId
from pydantic import BaseModel, Field


def emitted(*contracts: type[BaseModel]) -> str:
    diagnostics: list[object] = []
    text = "\n".join(effect_schema_lines(tuple(contracts), diagnostics))
    assert diagnostics == [], diagnostics
    return text


def diagnostics_for(*contracts: type[BaseModel]) -> list[str]:
    diagnostics: list[object] = []
    effect_schema_lines(tuple(contracts), diagnostics)
    return [item.code for item in diagnostics]


def test_wire_scalars_are_transformations() -> None:
    assert effect_schema_expression(datetime) == "Schema.Date"
    assert effect_schema_expression(UUID) == "Schema.UUID"
    assert effect_schema_expression(Decimal) == "Schema.BigDecimal"
    assert effect_schema_expression(int) == "Schema.Int"
    assert effect_schema_expression(date) == "Schema.String"
    assert effect_schema_expression(time) == "Schema.String"


def test_typescript_types_match_the_schema_transformations() -> None:
    assert typescript_type(datetime) == "Date"
    assert typescript_type(Decimal) == "BigDecimal.BigDecimal"
    assert typescript_type(UUID) == "string"
    assert typescript_type(date) == "string"


def test_field_constraints_become_schema_filters() -> None:
    class Bounded(BaseModel):
        limit: int = Field(20, ge=1, le=100)
        title: str = Field(min_length=1, max_length=200)
        slug: str = Field(pattern=r"^[a-z-]+$")
        tags: list[str] = Field(default_factory=list, max_length=5)

    text = emitted(Bounded)
    assert "Schema.Int.pipe(Schema.greaterThanOrEqualTo(1), Schema.lessThanOrEqualTo(100))" in text
    assert "Schema.String.pipe(Schema.minLength(1), Schema.maxLength(200))" in text
    assert 'Schema.pattern(new RegExp("^[a-z-]+$"))' in text
    assert "Schema.Array(Schema.String).pipe(Schema.maxItems(5))" in text


def test_entity_id_fields_emit_one_shared_branded_schema() -> None:
    NoteId = Annotated[str, EntityId("note")]

    class NoteView(BaseModel):
        note_id: NoteId
        related: list[NoteId]

    text = emitted(NoteView)
    assert (
        text.count('export const NoteIdSchema = Schema.String.pipe(Schema.brand("NoteId"));') == 1
    )
    assert "export type NoteId = typeof NoteIdSchema.Type;" in text
    assert "note_id: NoteIdSchema," in text
    assert "related: Schema.Array(NoteIdSchema)," in text
    assert typescript_type(NoteId) == "NoteId"


def test_every_contract_gets_a_standard_schema_export() -> None:
    class Thing(BaseModel):
        name: str

    text = emitted(Thing)
    assert "export const ThingStandard = Schema.standardSchemaV1(ThingSchema);" in text


def test_docstrings_and_descriptions_become_annotations() -> None:
    class Documented(BaseModel):
        """A documented contract."""

        name: str = Field(description="Display name.")

    text = emitted(Documented)
    assert (
        '.annotations({ identifier: "Documented", description: "A documented contract." });' in text
    )
    assert 'Schema.String.annotations({ description: "Display name." }),' in text


def test_js_incompatible_patterns_are_refused() -> None:
    class NamedGroup(BaseModel):
        value: str = Field(pattern=r"(?P<name>\w+)")

    assert "http.client_type_unsupported" in diagnostics_for(NamedGroup)


def test_numeric_constraints_on_non_numeric_bases_are_refused() -> None:
    class DecimalBound(BaseModel):
        amount: Decimal = Field(ge=0)

    assert "http.client_type_unsupported" in diagnostics_for(DecimalBound)


def test_brand_colliding_with_a_contract_name_is_refused() -> None:
    class NoteId(BaseModel):
        value: str

    class Holder(BaseModel):
        note_id: Annotated[str, EntityId("note")]

    assert "http.client_schema_name_collision" in diagnostics_for(NoteId, Holder)
