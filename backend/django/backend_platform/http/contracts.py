"""Wire names shared by runtime binding, OpenAPI, and client generation."""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from backend_platform.diagnostics import CompilationDiagnostic


@dataclass(frozen=True)
class EntityId:
    """Annotated marker branding a string field as one entity's identifier.

    `Annotated[str, EntityId("note")]` makes the generated client emit a
    branded Effect Schema (`NoteIdSchema`) and TypeScript type (`NoteId`),
    so identifiers of different entities are not mutually assignable in
    feature code. The server treats the field as a plain string; the brand
    exists purely in the generated contract.
    """

    entity: str


def wire_name(field_name: str, field: FieldInfo) -> str:
    validation = field.validation_alias or field.alias or field_name
    serialization = field.serialization_alias or field.alias or field_name
    if not isinstance(validation, str):
        # `validation_alias` also accepts `AliasPath`/`AliasChoices`, which name a
        # location in a nested payload rather than one wire field. A contract that
        # uses one has no single name to publish in OpenAPI or generate a client
        # property from, so it is refused rather than projected as its own repr.
        raise TypeError(f"{field_name}: wire aliases must be strings")
    if validation != serialization:
        raise ValueError(f"{field_name}: validation and serialization aliases must be identical")
    return validation


def contract_alias_diagnostics(
    contract: type[BaseModel],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    names: list[str] = []
    for field_name, field in contract.model_fields.items():
        try:
            names.append(wire_name(field_name, field))
        except (TypeError, ValueError) as error:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.contract_alias_unsupported",
                    f"{contract.__name__}.{field_name}",
                    str(error),
                )
            )
    if len(names) != len(set(names)):
        diagnostics.append(
            CompilationDiagnostic(
                "http.contract_alias_collision",
                contract.__name__,
                "wire field names must be unique",
            )
        )
    decorators = getattr(contract, "__pydantic_decorators__", None)
    for kind in (
        "field_validators",
        "model_validators",
        "field_serializers",
        "model_serializers",
    ):
        members = getattr(decorators, kind, {}) if decorators is not None else {}
        if members:
            diagnostics.append(
                CompilationDiagnostic(
                    "http.contract_behavior_not_schema_bound",
                    contract.__name__,
                    f"{kind} cannot be represented exactly in generated OpenAPI",
                )
            )
    if contract.model_computed_fields:
        diagnostics.append(
            CompilationDiagnostic(
                "http.contract_behavior_not_schema_bound",
                contract.__name__,
                "computed fields cannot be represented by the shared input/output contract",
            )
        )
    return tuple(diagnostics)


__all__ = ["EntityId", "contract_alias_diagnostics", "wire_name"]
