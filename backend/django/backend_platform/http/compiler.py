"""Compile HTTP edges, exact contracts, OpenAPI, and client artifacts."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import cast

from backend_platform.application import provider_semantic_identity
from backend_platform.application.identity_session import semantic_identity_session
from backend_platform.compiler.operations import (
    CompiledOperation,
    CounterfeitCompiledApplication,
    require_compiled_application,
)
from backend_platform.diagnostics import (
    ApplicationCompilationError,
    CompilationDiagnostic,
    fail_if_diagnostics,
)
from backend_platform.http._issuance import CompiledHttpApiMaterial, issue_compiled_http_api
from backend_platform.http.client import (
    build_typescript_client,
    client_identity_diagnostics,
    collect_model_contracts,
)
from backend_platform.http.contracts import contract_alias_diagnostics
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
    CounterfeitCompiledArtifact,
    HttpApiDefinition,
    HttpExecutionContextFactory,
    UnexposedOperation,
)
from backend_platform.http.edge_compilation import compile_edges
from backend_platform.http.identity import compiled_api_identity, http_api_identity
from backend_platform.http.openapi import build_openapi_json
from backend_platform.http.paths import normalize_path

_HTTP_VERIFICATIONS: dict[int, tuple[CompiledHttpApi, str, CompiledHttpApi]] = {}


def _compile_http_api(definition: HttpApiDefinition) -> CompiledHttpApi:
    application = require_compiled_application(definition.application)
    application_operations = {item.definition.operation_id: item for item in application.operations}
    context_bindings = tuple(
        item
        for item in application.topology.adapter_bindings
        if item.contract is HttpExecutionContextFactory
    )
    context_providers = tuple(item.provider for item in context_bindings)
    diagnostics = list(_topology_diagnostics(definition, application_operations, context_providers))
    diagnostics.extend(_closure_diagnostics(definition, application_operations))
    compiled, edge_diagnostics = compile_edges(
        definition,
        application_operations,
        application.topology.adapter_bindings,
    )
    diagnostics.extend(edge_diagnostics)
    compiled_operations = tuple(sorted(compiled, key=lambda item: item.definition.operation_id))
    diagnostics.extend(_contract_identity_diagnostics(compiled_operations))
    diagnostics.extend(client_identity_diagnostics(compiled_operations))
    fail_if_diagnostics(diagnostics)
    provisional = issue_compiled_http_api(
        CompiledHttpApiMaterial(
            definition.api_id,
            definition.title,
            definition.version,
            application,
            compiled_operations,
            cast(HttpExecutionContextFactory, context_bindings[0].provider),
            context_bindings[0].provider_identity
            or provider_semantic_identity(context_bindings[0].provider),
        )
    )
    openapi = build_openapi_json(provisional)
    client = build_typescript_client(provisional)
    return _seal_compiled_http_api(provisional, openapi, client)


def _seal_compiled_http_api(
    provisional: CompiledHttpApi,
    openapi_json: str,
    typescript_client: str,
) -> CompiledHttpApi:
    material = CompiledHttpApiMaterial(
        provisional.api_id,
        provisional.title,
        provisional.version,
        provisional.application,
        provisional.operations,
        provisional.context_factory,
        provisional.context_factory_identity,
        openapi_json=openapi_json,
        typescript_client=typescript_client,
    )
    unsigned = issue_compiled_http_api(material)
    digest = http_api_identity(unsigned)
    sealed = issue_compiled_http_api(
        replace(material, compilation_digest=digest, attestation=digest)
    )
    _HTTP_VERIFICATIONS[id(sealed)] = (sealed, digest, sealed)
    return sealed


def compile_http_api(definition: HttpApiDefinition) -> CompiledHttpApi:
    with semantic_identity_session():
        return _compile_http_api(definition)


def bind_http_application(
    declaration: CompiledHttpApi,
    application: object,
) -> CompiledHttpApi:
    """Bind the runtime application to the one compiled HTTP declaration."""

    with semantic_identity_session():
        approved = require_compiled_http_api(declaration)
        runtime = require_compiled_application(application)
        source = _source_http_definition(approved)
        return _compile_http_api(replace(source, application=runtime))


def verify_compiled_http_api(api: object) -> bool:
    try:
        require_compiled_http_api(api)
    except (CounterfeitCompiledArtifact, TypeError, ValueError):
        return False
    return True


def require_compiled_http_api(api: object) -> CompiledHttpApi:
    if not isinstance(api, CompiledHttpApi):
        raise TypeError("compiled HTTP consumers accept only CompiledHttpApi")
    digest = compiled_api_identity(api)
    cached = _HTTP_VERIFICATIONS.get(id(api))
    if (
        cached is not None
        and cached[0] is api
        and cached[1] == digest
        and digest == api.compilation_digest
        and api.has_attestation(digest)
    ):
        return cached[2]
    try:
        expected = _compile_http_api(_source_http_definition(api))
    except (ApplicationCompilationError, CounterfeitCompiledApplication) as error:
        raise CounterfeitCompiledArtifact(
            "compiled API no longer satisfies the compiler"
        ) from error
    if (
        digest != api.compilation_digest
        or not api.has_attestation(digest)
        or digest != compiled_api_identity(expected)
    ):
        raise CounterfeitCompiledArtifact(
            "compiled API no longer matches an independent compilation"
        )
    _HTTP_VERIFICATIONS[id(api)] = (api, digest, expected)
    return expected


def _source_http_definition(api: CompiledHttpApi) -> HttpApiDefinition:
    exposed = {item.definition.operation_id for item in api.operations}
    unexposed = tuple(
        UnexposedOperation(
            reason="admission reconstruction",
            operation_id=item.definition.operation_id,
        )
        for item in api.application.operations
        if item.definition.operation_id not in exposed
    )
    return HttpApiDefinition(
        api.api_id,
        api.title,
        api.version,
        api.application,
        tuple(item.definition for item in api.operations),
        unexposed,
    )


def _closure_diagnostics(
    definition: HttpApiDefinition,
    operations: dict[str, CompiledOperation],
) -> tuple[CompilationDiagnostic, ...]:
    """Nothing compiled into the application may drop off the API by accident.

    The courtroom's orphan-declaration row runs in both directions. A route for
    an operation the application does not declare was already refused; an
    operation the application declares that no route and no `unexposed` entry
    mentions was silently unreachable, which is how an endpoint disappears in a
    refactor without a single test changing colour.
    """

    routed = {item.operation_id for item in definition.operations}
    excused = {item.operation_id for item in definition.unexposed}
    diagnostics: list[CompilationDiagnostic] = []
    for identity in sorted(routed & excused):
        diagnostics.append(
            _diagnostic(
                "http.unexposed_conflict", identity, "is both routed and declared unexposed"
            )
        )
    for identity in sorted(excused - operations.keys()):
        diagnostics.append(
            _diagnostic(
                "http.unexposed_unknown", identity, "is not an operation of this application"
            )
        )
    for identity in sorted(operations.keys() - routed - excused):
        diagnostics.append(
            _diagnostic(
                "http.operation_unbound",
                identity,
                "must be bound to a route or declared unexposed with a reason",
            )
        )
    for item in definition.unexposed:
        if not item.reason.strip():
            diagnostics.append(
                _diagnostic("http.unexposed_unreasoned", item.operation_id, "requires a reason")
            )
    return tuple(diagnostics)


def _topology_diagnostics(
    definition: HttpApiDefinition,
    operations: dict[str, CompiledOperation],
    context_bindings: tuple[object, ...],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    # Application compilation already rejects duplicate contract bindings, so
    # only the zero-cardinality case can reach the HTTP compiler.
    if not context_bindings:
        diagnostics.append(
            _diagnostic(
                "http.context_factory_missing",
                definition.api_id,
                "expected one HttpExecutionContextFactory; found 0",
            )
        )
    identities = [item.operation_id for item in definition.operations]
    for identity, count in Counter(identities).items():
        if count > 1:
            diagnostics.append(
                _diagnostic("http.operation_duplicate", identity, f"bound {count} times")
            )
    route_keys: Counter[tuple[str, str]] = Counter(
        (item.method.value, normalize_path(item.path)) for item in definition.operations
    )
    for (method, path), count in route_keys.items():
        if count > 1:
            diagnostics.append(
                _diagnostic("http.route_duplicate", f"{method} {path}", f"bound {count} times")
            )
    diagnostics.extend(_schema_diagnostics(definition, operations))
    return tuple(diagnostics)


def _schema_diagnostics(
    definition: HttpApiDefinition,
    operations: dict[str, CompiledOperation],
) -> tuple[CompilationDiagnostic, ...]:
    """Contract names must be globally unique.

    Both the OpenAPI components map and the generated client index schemas by
    bare class name, so two different contracts called `Problem` would silently
    collapse into one and clients would decode the wrong shape.
    """

    contracts = tuple(
        contract
        for edge in definition.operations
        if (operation := operations.get(edge.operation_id)) is not None
        for contract in (
            operation.definition.input_contract,
            operation.definition.output_contract,
            *(problem.contract for problem in operation.definition.problems),
        )
    )
    diagnostics: list[CompilationDiagnostic] = []
    for name in sorted({contract.__name__ for contract in contracts}):
        identities_for_name = {
            (contract.__module__, contract.__qualname__)
            for contract in contracts
            if contract.__name__ == name
        }
        if len(identities_for_name) > 1:
            diagnostics.append(
                _diagnostic(
                    "http.schema_name_collision",
                    name,
                    "generated client schema names must be globally unique",
                )
            )
    return tuple(diagnostics)


def _contract_identity_diagnostics(
    operations: tuple[CompiledHttpOperation, ...],
) -> tuple[CompilationDiagnostic, ...]:
    diagnostics: list[CompilationDiagnostic] = []
    by_name: dict[str, set[tuple[str, str]]] = {}
    for contract in collect_model_contracts(operations):
        diagnostics.extend(contract_alias_diagnostics(contract))
        by_name.setdefault(contract.__name__, set()).add(
            (contract.__module__, contract.__qualname__)
        )
    for name, identities in sorted(by_name.items()):
        if len(identities) > 1:
            diagnostics.append(
                _diagnostic(
                    "http.schema_name_collision",
                    name,
                    "generated artifacts require globally unique model names",
                )
            )
    return tuple(diagnostics)


def _diagnostic(code: str, location: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"http.{location}", message)


__all__ = [
    "compile_http_api",
    "require_compiled_http_api",
    "verify_compiled_http_api",
]
