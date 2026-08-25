from __future__ import annotations

import pytest
from backend_platform.application.definitions import AuthorityDefinition, DomainDefinition
from backend_platform.compiler.operations import compile_application
from backend_platform.compiler.read_authorities import validate_read_authorities
from backend_platform.diagnostics import ApplicationCompilationError
from backend_platform.operations.definitions import QueryPosture

from tests.unit.compiled.fixtures import (
    READ_PLAN,
    SETTINGS_AUTHORITY,
    WIDGET_AUTHORITY,
    WIDGETS,
    WRITE_PLAN,
    application,
    mutation_operation,
    query_operation,
)


def _codes(error: ApplicationCompilationError) -> tuple[str, ...]:
    return tuple(item.code for item in error.diagnostics)


def test_query_reads_compile_and_are_lowered() -> None:
    compiled = compile_application(
        application(query_operation(QueryPosture(reads=(WIDGET_AUTHORITY,))))
    )
    definition = compiled.operation("widgets.get_widget").definition
    assert definition.read_authorities == ("widgets.record",)
    assert compiled.operation("widgets.create_widget").definition.read_authorities == ()


def test_query_without_reads_is_refused() -> None:
    with pytest.raises(ApplicationCompilationError) as error:
        compile_application(application(query_operation(None)))
    assert "operation.query_reads_missing" in _codes(error.value)


def test_dangling_read_is_refused() -> None:
    ghost = AuthorityDefinition(authority_id="ghost.records", owner_domain="ghost")
    with pytest.raises(ApplicationCompilationError) as error:
        compile_application(application(query_operation(QueryPosture(reads=(ghost,)))))
    assert "authority.foreign_read" in _codes(error.value)


def test_imposter_read_object_is_refused() -> None:
    imposter = AuthorityDefinition(authority_id="widgets.record", owner_domain="elsewhere")
    with pytest.raises(ApplicationCompilationError) as error:
        compile_application(application(query_operation(QueryPosture(reads=(imposter,)))))
    assert "authority.foreign_read" in _codes(error.value)


def test_same_domain_read_object_must_be_admitted() -> None:
    twin = AuthorityDefinition(authority_id="widgets.record", owner_domain="widgets")
    with pytest.raises(ValueError, match="reads an authority object"):
        DomainDefinition(
            identity=WIDGETS,
            authorities=(WIDGET_AUTHORITY,),
            operations=(query_operation(QueryPosture(reads=(twin,))), mutation_operation()),
            authorization_plans=(READ_PLAN, WRITE_PLAN),
        )


def test_mutation_smuggling_reads_is_refused() -> None:
    mutation = mutation_operation()
    object.__setattr__(mutation, "read_authorities", ("widgets.record",))
    diagnostics = validate_read_authorities(mutation, (WIDGET_AUTHORITY,))
    assert [item.code for item in diagnostics] == ["operation.mutation_reads_forbidden"]


def test_reads_are_part_of_the_application_digest() -> None:
    narrow = compile_application(
        application(
            query_operation(QueryPosture(reads=(WIDGET_AUTHORITY,))),
            authorities=(WIDGET_AUTHORITY, SETTINGS_AUTHORITY),
        )
    )
    wide = compile_application(
        application(
            query_operation(QueryPosture(reads=(WIDGET_AUTHORITY, SETTINGS_AUTHORITY))),
            authorities=(WIDGET_AUTHORITY, SETTINGS_AUTHORITY),
        )
    )
    assert narrow.compilation_digest != wide.compilation_digest
