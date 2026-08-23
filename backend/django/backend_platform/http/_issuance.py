"""Private construction authority for compiled HTTP artifacts.

The public HTTP facade exposes declarations and opaque compiled artifacts.  It
does not expose the material or issuer functions below.  Keeping construction
in one private module gives the compiler and its attestation service one honest
boundary to share without teaching the artifact definitions how to compile
themselves.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from backend_platform.application.semantics import ProviderSemanticIdentity
from backend_platform.compiler.operations import CompiledApplication, CompiledOperation

if TYPE_CHECKING:
    from backend_platform.http.definitions import (
        CompiledHttpApi,
        CompiledHttpOperation,
        HttpExecutionContextFactory,
        HttpOperationDefinition,
    )


COMPILER_SEAL = object()


@dataclass(frozen=True, slots=True)
class CompiledHttpApiMaterial:
    api_id: str
    title: str
    version: str
    application: CompiledApplication
    operations: tuple[CompiledHttpOperation, ...]
    context_factory: HttpExecutionContextFactory
    context_factory_identity: ProviderSemanticIdentity
    compilation_digest: str = ""
    openapi_json: str = ""
    typescript_client: str = ""
    attestation: str = ""


@dataclass(frozen=True, slots=True)
class CompiledHttpOperationMaterial:
    definition: HttpOperationDefinition
    operation: CompiledOperation
    response_contracts: tuple[tuple[int, type[object]], ...]
    query_plan: object | None = None


def issue_compiled_http_operation(
    definition: HttpOperationDefinition,
    operation: CompiledOperation,
    response_contracts: tuple[tuple[int, type[object]], ...],
    query_plan: object | None = None,
) -> CompiledHttpOperation:
    from backend_platform.http.definitions import CompiledHttpOperation

    return CompiledHttpOperation(
        COMPILER_SEAL,
        CompiledHttpOperationMaterial(
            definition,
            operation,
            response_contracts,
            query_plan,
        ),
    )


def issue_compiled_http_api(material: CompiledHttpApiMaterial) -> CompiledHttpApi:
    from backend_platform.http.definitions import CompiledHttpApi

    return CompiledHttpApi(COMPILER_SEAL, material)


__all__ = [
    "CompiledHttpApiMaterial",
    "CompiledHttpOperationMaterial",
    "issue_compiled_http_api",
    "issue_compiled_http_operation",
]
