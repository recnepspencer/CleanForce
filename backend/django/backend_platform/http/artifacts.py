"""Sealed artifacts issued by the compiled HTTP compiler.

Declarations live in :mod:`backend_platform.http.definitions`; keeping the
opaque runtime artifacts here prevents the declaration module from becoming a
second compiler/runtime responsibility as transport capabilities grow.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from backend_platform.application.semantics import ProviderSemanticIdentity
from backend_platform.compiler.operations import CompiledApplication, CompiledOperation
from backend_platform.http._issuance import (
    COMPILER_SEAL,
    CompiledHttpApiMaterial,
    CompiledHttpOperationMaterial,
)
from backend_platform.http.definitions import HttpExecutionContextFactory, HttpOperationDefinition

if TYPE_CHECKING:
    from backend_platform.http.definitions import CompiledHttpApi as CompiledHttpApiType


class CounterfeitCompiledArtifact(PermissionError):
    pass


@dataclass(frozen=True, slots=True)
class GeneratedArtifact:
    relative_path: str
    contents: str


def generated_artifacts(api: CompiledHttpApiType) -> tuple[GeneratedArtifact, ...]:
    from backend_platform.http.compiler import require_compiled_http_api

    require_compiled_http_api(api)
    return (
        GeneratedArtifact(f"openapi/{api.api_id}.json", api.openapi_json),
        GeneratedArtifact(f"clients/{api.api_id}.ts", api.typescript_client),
    )


def write_artifacts(api: CompiledHttpApiType, root: Path) -> tuple[Path, ...]:
    written: list[Path] = []
    for artifact in generated_artifacts(api):
        destination = root / artifact.relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(artifact.contents, encoding="utf-8", newline="\n")
        written.append(destination)
    return tuple(written)


def artifact_drift(api: CompiledHttpApiType, root: Path) -> tuple[str, ...]:
    """Return checked-in artifacts that no longer match the compiled API."""

    drifted: list[str] = []
    for artifact in generated_artifacts(api):
        destination = root / artifact.relative_path
        if (
            not destination.is_file()
            or destination.read_text(encoding="utf-8") != artifact.contents
        ):
            drifted.append(artifact.relative_path)
    return tuple(drifted)


class CompiledHttpOperation:
    """Opaque, read-only edge issued by the HTTP compiler."""

    __slots__ = ("_definition", "_operation", "_query_plan", "_response_contracts")
    _definition: HttpOperationDefinition
    _operation: CompiledOperation
    _query_plan: object | None
    _response_contracts: tuple[tuple[int, type[object]], ...]

    def __init__(self, seal: object, material: CompiledHttpOperationMaterial) -> None:
        if seal is not COMPILER_SEAL:
            raise CounterfeitCompiledArtifact(
                "compiled HTTP operations are issued only by compile_http_api"
            )
        object.__setattr__(self, "_definition", material.definition)
        object.__setattr__(self, "_operation", material.operation)
        object.__setattr__(self, "_response_contracts", material.response_contracts)
        object.__setattr__(self, "_query_plan", material.query_plan)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("compiled HTTP operations are immutable")

    @property
    def definition(self) -> HttpOperationDefinition:
        return self._definition

    @property
    def operation(self) -> CompiledOperation:
        return self._operation

    @property
    def response_contracts(self) -> tuple[tuple[int, type[object]], ...]:
        return self._response_contracts

    @property
    def query_plan(self) -> object | None:
        return self._query_plan


class CompiledHttpApi:
    """Opaque API carrying the exact artifacts approved during compilation."""

    __slots__ = (
        "_api_id",
        "_application",
        "_attestation",
        "_compilation_digest",
        "_context_factory",
        "_context_factory_identity",
        "_openapi_json",
        "_operations",
        "_title",
        "_typescript_client",
        "_version",
    )
    _api_id: str
    _application: CompiledApplication
    _attestation: str
    _compilation_digest: str
    _context_factory: HttpExecutionContextFactory
    _context_factory_identity: ProviderSemanticIdentity
    _openapi_json: str
    _operations: tuple[CompiledHttpOperation, ...]
    _title: str
    _typescript_client: str
    _version: str

    def __init__(self, seal: object, material: CompiledHttpApiMaterial) -> None:
        if seal is not COMPILER_SEAL:
            raise CounterfeitCompiledArtifact(
                "compiled HTTP APIs are issued only by compile_http_api"
            )
        object.__setattr__(self, "_api_id", material.api_id)
        object.__setattr__(self, "_title", material.title)
        object.__setattr__(self, "_version", material.version)
        object.__setattr__(self, "_application", material.application)
        object.__setattr__(self, "_operations", material.operations)
        object.__setattr__(self, "_context_factory", material.context_factory)
        object.__setattr__(self, "_context_factory_identity", material.context_factory_identity)
        object.__setattr__(self, "_compilation_digest", material.compilation_digest)
        object.__setattr__(self, "_openapi_json", material.openapi_json)
        object.__setattr__(self, "_typescript_client", material.typescript_client)
        object.__setattr__(self, "_attestation", material.attestation)

    def __setattr__(self, name: str, value: object) -> None:
        del name, value
        raise AttributeError("compiled HTTP APIs are immutable")

    @property
    def api_id(self) -> str:
        return self._api_id

    @property
    def title(self) -> str:
        return self._title

    @property
    def version(self) -> str:
        return self._version

    @property
    def application(self) -> CompiledApplication:
        return self._application

    @property
    def transport_id(self) -> str:
        return "http"

    @property
    def operations(self) -> tuple[CompiledHttpOperation, ...]:
        return self._operations

    @property
    def context_factory(self) -> HttpExecutionContextFactory:
        return self._context_factory

    @property
    def context_factory_identity(self) -> ProviderSemanticIdentity:
        return self._context_factory_identity

    @property
    def compilation_digest(self) -> str:
        return self._compilation_digest

    @property
    def openapi_json(self) -> str:
        return self._openapi_json

    @property
    def typescript_client(self) -> str:
        return self._typescript_client

    def has_attestation(self, expected: str) -> bool:
        """Compare an issuer-computed attestation without exposing its value."""

        return hmac.compare_digest(expected, self._attestation)

    @property
    def operation_ids(self) -> tuple[str, ...]:
        return tuple(item.definition.operation_id for item in self.operations)


__all__ = [
    "CompiledHttpApi",
    "CompiledHttpOperation",
    "CounterfeitCompiledArtifact",
    "GeneratedArtifact",
    "artifact_drift",
    "generated_artifacts",
    "write_artifacts",
]
