from __future__ import annotations

import json

import pytest
from backend_platform.compiler.operations import compile_application
from backend_platform.diagnostics import ApplicationCompilationError
from backend_platform.http.compiler import compile_http_api
from backend_platform.operations.definitions import ProblemDefinition, QueryPosture

from tests.unit.compiled.fixtures import (
    WIDGET_AUTHORITY,
    WIDGETS,
    WidgetProblem,
    application,
    http_definition,
    query_operation,
)


@pytest.fixture(scope="module")
def compiled_api():
    compiled = compile_application(
        application(query_operation(QueryPosture(reads=(WIDGET_AUTHORITY,))))
    )
    return compile_http_api(http_definition(compiled))


def test_client_emits_descriptors_and_manifest(compiled_api) -> None:
    client = compiled_api.typescript_client
    assert 'import { Schema } from "effect";' in client
    assert 'export const DESCRIPTOR_CONTRACT_VERSION = "1.1.0";' in client
    assert 'kind: "query",' in client
    assert 'scope: "single",' in client
    assert 'reads: ["widgets.record"],' in client
    assert 'kind: "mutation",' in client
    assert 'semantics: "create",' in client
    assert 'retry: "never",' in client
    assert 'writes: ["widgets.record"],' in client
    assert "export const compiledOperationManifest = Object.freeze({" in client
    assert f'applicationDigest: "{compiled_api.application.compilation_digest}",' in client


def test_client_decodes_through_effect_schemas(compiled_api) -> None:
    client = compiled_api.typescript_client
    assert "export const WidgetViewSchema = Schema.Struct({" in client
    assert "decodeSuccess: decodeWith(WidgetViewSchema)," in client
    assert "compiledOperationFunctions" not in client


def test_client_encodes_inputs_before_the_wire(compiled_api) -> None:
    client = compiled_api.typescript_client
    assert "const encodeWith =" in client
    assert "const encoded = encodeWith(CreateWidgetSchema)(input);" in client
    assert "const encoded = encodeWith(WidgetQuerySchema)(input);" in client
    assert (
        '{ kind: "inputDefect", operationId: "widgets.create_widget", issues: encoded.issues }'
        in client
    )
    assert "body: wire" in client
    assert "encodeURIComponent(String(wire.widget_id))" in client
    assert (
        '| { readonly kind: "inputDefect"; readonly operationId: string; readonly issues: unknown };'
        in client
    )


def test_openapi_carries_the_authority_ledger(compiled_api) -> None:
    document = json.loads(compiled_api.openapi_json)
    query = document["paths"]["/widgets/{widget_id}"]["get"]
    mutation = document["paths"]["/widgets"]["post"]
    assert query["x-compiled-operation-kind"] == "query"
    assert query["x-compiled-reads"] == ["widgets.record"]
    assert "x-compiled-writes" not in query
    assert mutation["x-compiled-operation-kind"] == "mutation"
    assert mutation["x-compiled-writes"] == ["widgets.record"]
    assert "x-compiled-reads" not in mutation


def test_problems_sharing_a_status_are_refused() -> None:
    missing = WIDGETS.problem("widget_missing")
    vanished = WIDGETS.problem("widget_vanished")
    query = query_operation(
        QueryPosture(reads=(WIDGET_AUTHORITY,)),
        problems=(
            ProblemDefinition(
                identity=missing, status=404, payload=WidgetProblem, code="widget_missing"
            ),
            ProblemDefinition(
                identity=vanished, status=404, payload=WidgetProblem, code="widget_vanished"
            ),
        ),
    )
    compiled = compile_application(application(query))
    with pytest.raises(ApplicationCompilationError) as error:
        compile_http_api(http_definition(compiled))
    assert "http.client_problem_status_ambiguous" in [item.code for item in error.value.diagnostics]


def test_declared_problems_enter_the_descriptor() -> None:
    missing = WIDGETS.problem("widget_missing")
    query = query_operation(
        QueryPosture(reads=(WIDGET_AUTHORITY,)),
        problems=(
            ProblemDefinition(
                identity=missing, status=404, payload=WidgetProblem, code="widget_missing"
            ),
        ),
    )
    compiled = compile_application(application(query))
    api = compile_http_api(http_definition(compiled))
    client = api.typescript_client
    assert '{ problemId: "widgets.widget_missing", status: 404, code: "widget_missing" },' in client
    assert (
        '404: { problemId: "widgets.widget_missing", decode: decodeWith(WidgetProblemSchema) },'
        in client
    )
