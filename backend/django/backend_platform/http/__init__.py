"""The compiled HTTP transport.

`compiler` approves an API, `openapi` describes what was approved without ever
reading a router, `problems` decides what a failure renders as, and `django`
plus `binding` install it. `inventory` is the only place the three witnesses —
compiled, installed, documented — are brought together.

`django` and `binding` are deliberately not re-exported. Importing this package
must not pull in Ninja, or the compiler-side modules could not be proved
framework-independent.
"""

from backend_platform.http.artifacts import (
    GeneratedArtifact,
    artifact_drift,
    generated_artifacts,
    write_artifacts,
)
from backend_platform.http.client import (
    build_typescript_contract,
    generate_typescript_client,
    typescript_type,
)
from backend_platform.http.compiler import bind_http_application, compile_http_api
from backend_platform.http.definitions import (
    CompiledHttpApi,
    CompiledHttpOperation,
    CounterfeitCompiledArtifact,
    DomainHttpDefinition,
    HttpApiDefinition,
    HttpBinaryResponse,
    HttpCompositeBinding,
    HttpContentDisposition,
    HttpExecutionContextFactory,
    HttpFileBinding,
    HttpFileResponse,
    HttpInputLocation,
    HttpMethod,
    HttpMultipartBinding,
    HttpOperationDefinition,
    HttpSignedExternalBinding,
    UnexposedOperation,
)
from backend_platform.http.identity import compiled_api_identity
from backend_platform.http.openapi import compiled_openapi_document, openapi_json
from backend_platform.http.problems import PLATFORM_RESPONSES, PlatformProblem, classify_failure
from backend_platform.http.retry import EdgeRetry
from backend_platform.http.signed_admission import (
    SignedBodyHandle,
    SignedExternalAdmission,
    SignedExternalDisabled,
)

__all__ = [
    "PLATFORM_RESPONSES",
    "CompiledHttpApi",
    "CompiledHttpOperation",
    "CounterfeitCompiledArtifact",
    "DomainHttpDefinition",
    "EdgeRetry",
    "GeneratedArtifact",
    "HttpApiDefinition",
    "HttpBinaryResponse",
    "HttpCompositeBinding",
    "HttpContentDisposition",
    "HttpExecutionContextFactory",
    "HttpInputLocation",
    "HttpFileBinding",
    "HttpFileResponse",
    "HttpSignedExternalBinding",
    "HttpMethod",
    "HttpMultipartBinding",
    "HttpOperationDefinition",
    "PlatformProblem",
    "UnexposedOperation",
    "artifact_drift",
    "bind_http_application",
    "build_typescript_contract",
    "classify_failure",
    "SignedBodyHandle",
    "SignedExternalAdmission",
    "SignedExternalDisabled",
    "compile_http_api",
    "compiled_api_identity",
    "compiled_openapi_document",
    "generate_typescript_client",
    "generated_artifacts",
    "openapi_json",
    "typescript_type",
    "write_artifacts",
]
