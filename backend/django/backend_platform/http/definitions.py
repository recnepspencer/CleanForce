"""What an HTTP transport edge declares, and what compiling one produces.

The declarations are ordinary data. The compiled artifacts are not: they are
sealed, so `compile_http_api` is the only way to obtain one, and they carry the
digest of what the compiler approved so that taking one apart and putting it
back together is detectable at installation.

`unexposed` is what keeps the world closed in the other direction. Compilation
already refuses a route for an operation the application does not declare; the
converse — an operation compiled into the application that quietly receives no
route at all — needs a place for the author to say so on purpose.
"""

from __future__ import annotations

from dataclasses import InitVar, dataclass, field
from enum import StrEnum
from typing import Protocol

from backend_platform.application.definitions import DomainDefinition
from backend_platform.authorization import ExecutionContext
from backend_platform.compiler.operations import CompiledApplication
from backend_platform.http.retry import EdgeRetry
from backend_platform.operations.definitions import OperationDefinition
from backend_platform.source_coordinates import SourceCoordinate, capture_source_coordinate


class HttpMethod(StrEnum):
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    PATCH = "PATCH"
    DELETE = "DELETE"


class HttpInputLocation(StrEnum):
    BODY = "body"
    QUERY = "query"
    PATH = "path"
    COMPOSITE = "composite"
    MULTIPART = "multipart"


@dataclass(frozen=True, slots=True)
class HttpCompositeBinding:
    """Where the members of one canonical operation input arrive from."""

    path_fields: tuple[str, ...] = ()
    query_field: str | None = None
    body_field: str | None = None


class HttpContentDisposition(StrEnum):
    INLINE = "inline"
    ATTACHMENT = "attachment"


@dataclass(frozen=True, slots=True)
class HttpFileBinding:
    """How one multipart file becomes fields of the canonical input contract."""

    part_name: str
    content_field: str
    accepted_media_types: tuple[str, ...]
    max_bytes: int
    content_type_field: str | None = None
    filename_field: str | None = None


@dataclass(frozen=True, slots=True)
class HttpMultipartBinding:
    """The complete, bounded multipart representation of one operation input."""

    files: tuple[HttpFileBinding, ...]
    form_fields: tuple[str, ...] = ()
    path_fields: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class HttpBinaryResponse:
    """How a typed output contract is rendered as bounded binary content."""

    content_field: str
    content_type_field: str
    media_types: tuple[str, ...]
    max_bytes: int
    filename_field: str | None = None
    disposition: HttpContentDisposition = HttpContentDisposition.INLINE


@dataclass(frozen=True, slots=True)
class HttpFileResponse:
    """A bounded streaming file artifact returned by an operation."""

    media_types: tuple[str, ...]
    max_bytes: int


@dataclass(frozen=True, slots=True)
class HttpSignedExternalBinding:
    """A raw-body admission provider resolved from compiled adapter bindings."""

    admission_contract: type[object]
    max_bytes: int
    representation: str = "signed_body"
    terminal_statuses: tuple[int, ...] = (204,)
    required_headers: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.max_bytes <= 0:
            raise ValueError("signed external bodies require a positive byte limit")
        if not self.representation.strip():
            raise ValueError("signed external representations require a name")
        if any(status < 100 or status > 599 for status in self.terminal_statuses):
            raise ValueError("signed external terminal statuses must be HTTP statuses")
        if len(set(self.required_headers)) != len(self.required_headers):
            raise ValueError("signed external headers must be unique")
        if any(not header.strip() for header in self.required_headers):
            raise ValueError("signed external headers must be nonblank")


class HttpExecutionContextFactory(Protocol):
    def from_request(self, request: object) -> ExecutionContext: ...


def _runtime_value(value: object) -> object:
    return value


@dataclass(frozen=True, slots=True)
class HttpOperationDefinition:
    operation_id: str = ""
    method: HttpMethod = HttpMethod.GET
    path: str = ""
    input_location: HttpInputLocation = HttpInputLocation.PATH
    success_status: int = 200
    summary: str = ""
    tags: tuple[str, ...] = ()
    operation: InitVar[OperationDefinition | None] = None
    retry: EdgeRetry = EdgeRetry.NEVER
    composite_binding: HttpCompositeBinding | None = None
    multipart_binding: HttpMultipartBinding | None = None
    binary_response: HttpBinaryResponse | None = None
    file_response: HttpFileResponse | None = None
    signed_external_binding: HttpSignedExternalBinding | None = None
    source: SourceCoordinate | None = field(
        default_factory=capture_source_coordinate,
        compare=False,
        repr=False,
    )
    _operation_definition: OperationDefinition | None = field(
        init=False,
        default=None,
        compare=False,
        repr=False,
    )
    """Whether anything upstream of this edge may repeat the request.

    Defaulted, but not defaulted to permissive: an author who says nothing gets
    the edge that promises least, and `compile_http_api` refuses that default on
    `PUT` and `DELETE` because HTTP infrastructure retries those regardless. The
    quiet path is the safe one and the unsafe one has to be written down.
    """

    def __post_init__(self, operation: OperationDefinition | None) -> None:
        if not self.path.startswith("/"):
            raise ValueError("HTTP paths must start with '/'")
        if not self.summary.strip():
            raise ValueError("HTTP operations require a nonblank summary")
        if operation is None and not self.operation_id:
            raise TypeError("HTTP edges require an operation definition")
        if operation is not None and self.operation_id:
            raise TypeError("HTTP edges cannot declare both operation and operation_id")
        if operation is not None:
            if not isinstance(_runtime_value(operation), OperationDefinition):
                raise TypeError("HTTP operation must be a compiled operation definition")
            object.__setattr__(self, "operation_id", operation.operation_id)
            object.__setattr__(self, "_operation_definition", operation)
        if self.signed_external_binding is not None:
            if self.input_location is not HttpInputLocation.BODY:
                raise ValueError("signed external admission requires BODY input location")
            if self.composite_binding is not None or self.multipart_binding is not None:
                raise ValueError("signed external admission cannot combine body bindings")

    @property
    def operation_definition(self) -> OperationDefinition | None:
        return self._operation_definition


@dataclass(frozen=True, slots=True)
class UnexposedOperation:
    """An application operation deliberately given no HTTP route.

    The reason is required. An operation drops off the API either because
    somebody decided it should or because somebody forgot, and those two have to
    look different in the source.
    """

    reason: str
    operation: InitVar[OperationDefinition | None] = None
    operation_id: str = ""
    _operation_definition: OperationDefinition | None = field(
        init=False,
        default=None,
        compare=False,
        repr=False,
    )

    def __post_init__(self, operation: OperationDefinition | None) -> None:
        if not self.reason.strip():
            raise ValueError("unexposed operations require a nonblank reason")
        if operation is None and not self.operation_id:
            raise TypeError("unexposed decisions require an operation definition")
        if operation is not None and self.operation_id:
            raise TypeError("unexposed decisions cannot declare both operation and operation_id")
        if operation is not None:
            if not isinstance(_runtime_value(operation), OperationDefinition):
                raise TypeError("unexposed operation must be an operation definition")
            object.__setattr__(self, "operation_id", operation.operation_id)
            object.__setattr__(self, "_operation_definition", operation)

    @property
    def operation_definition(self) -> OperationDefinition | None:
        return self._operation_definition


@dataclass(frozen=True, slots=True)
class DomainHttpDefinition:
    domain: DomainDefinition
    title: str
    operations: tuple[HttpOperationDefinition, ...]
    tags: tuple[str, ...] = ()
    unexposed: tuple[UnexposedOperation, ...] = ()

    def __post_init__(self) -> None:
        from backend_platform.http.domain_http import admitted_http_operations

        object.__setattr__(
            self,
            "operations",
            admitted_http_operations(
                self.domain,
                self.operations,
                self.tags,
                self.unexposed,
            ),
        )


@dataclass(frozen=True, slots=True)
class HttpApiDefinition:
    api_id: str
    title: str
    version: str
    application: CompiledApplication
    operations: tuple[HttpOperationDefinition, ...]
    unexposed: tuple[UnexposedOperation, ...] = ()


def __getattr__(name: str) -> object:
    """Lazily preserve the historical artifact imports without a cycle."""

    if name in {"CompiledHttpApi", "CompiledHttpOperation", "CounterfeitCompiledArtifact"}:
        from backend_platform.http import artifacts

        return getattr(artifacts, name)
    raise AttributeError(name)
