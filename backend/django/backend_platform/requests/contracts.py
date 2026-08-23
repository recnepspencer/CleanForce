"""Core typed request contract and public request variants."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Any, ClassVar, Generic, TypeVar, cast

from django.http import HttpRequest
from pydantic import ConfigDict, PrivateAttr

from backend_platform.contracts import InputContract
from backend_platform.requests.access_contract import RequestAccessMixin
from backend_platform.requests.declaration_contract import RequestDeclarationMixin
from backend_platform.requests.errors import RequestBindingError
from backend_platform.requests.request_types import RequestBindingState, RequestOperationKind
from backend_platform.requests.rules import RequestFieldRules

if TYPE_CHECKING:
    from backend_platform.authorization.policy.decisions import (
        AccessActionDecision,
        VisibilityDecision,
    )
    from backend_platform.authorization.runtime.contracts import AuthorizationDecision
    from backend_platform.requests.preparation import RequestPreparation

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
QueryT = TypeVar("QueryT")
PayloadT = TypeVar("PayloadT")
NormalizedT = TypeVar("NormalizedT")


class RequestContract(
    RequestDeclarationMixin,
    RequestAccessMixin,
    InputContract,
    Generic[IdentityT, PathT, QueryT, PayloadT, NormalizedT],
):
    is_framework_request_base: ClassVar[bool] = False
    requires_identity: ClassVar[bool] = False
    requires_path: ClassVar[bool] = False
    requires_query: ClassVar[bool] = False
    requires_payload: ClassVar[bool] = False
    path_binding: ClassVar[object | None] = None
    path_artifact: ClassVar[type[object] | None] = None
    payload_contract: ClassVar[type[object] | None] = None
    query_contract: ClassVar[type[object] | None] = None
    identity_resolver: ClassVar[Callable[[HttpRequest], object] | None] = None
    payload_arg: ClassVar[str] = "data"
    access_action: ClassVar[object | None] = None
    access_visibility: ClassVar[object | None] = None
    operation_kind: ClassVar[RequestOperationKind | None] = None

    binding: RequestBindingState[IdentityT, PathT, QueryT, PayloadT]
    _normalized_cache: NormalizedT | None = PrivateAttr(default=None)
    _normalized_cached: bool = PrivateAttr(default=False)
    _access_action_decision: AccessActionDecision | None = PrivateAttr(default=None)
    _visibility_decision: VisibilityDecision | None = PrivateAttr(default=None)
    model_config = ConfigDict(ignored_types=(type,))

    @classmethod
    def from_binding(
        cls,
        binding: RequestBindingState[IdentityT, PathT, QueryT, PayloadT],
    ) -> RequestContract[IdentityT, PathT, QueryT, PayloadT, NormalizedT]:
        return cls(binding=binding)

    def authorize(self) -> None:
        return None

    def prepare_for_validation(self) -> RequestPreparation | None:
        return None

    def validate_request(self) -> tuple[dict[str, object], ...]:
        return ()

    def rules(self) -> tuple[RequestFieldRules, ...]:
        return ()

    def after_validation(self) -> tuple[dict[str, object], ...]:
        return ()

    def normalize(self) -> NormalizedT | None:
        return None

    def normalized(self) -> NormalizedT | None:
        if self._normalized_cached:
            return self._normalized_cache
        normalized = self.normalize()
        object.__setattr__(self, "_normalized_cache", normalized)
        object.__setattr__(self, "_normalized_cached", True)
        return normalized

    @classmethod
    def validate_binding_state(
        cls,
        binding: RequestBindingState[IdentityT, PathT, QueryT, PayloadT],
    ) -> tuple[dict[str, object], ...]:
        errors: list[dict[str, object]] = []
        if cls.requires_identity and binding.identity is None:
            errors.append({"loc": ("identity",), "msg": "Identity is required.", "type": "missing"})
        if cls.requires_path and binding.path is None:
            errors.append({"loc": ("path",), "msg": "Path input is required.", "type": "missing"})
        if cls.requires_query and binding.query is None:
            errors.append({"loc": ("query",), "msg": "Query input is required.", "type": "missing"})
        if cls.requires_payload and binding.payload is None:
            errors.append({"loc": ("payload",), "msg": "Payload is required.", "type": "missing"})
        return tuple(errors)

    @property
    def request(self) -> HttpRequest:
        return self.binding.http_request

    @property
    def identity(self) -> IdentityT | None:
        return self.binding.identity

    @property
    def path(self) -> PathT | None:
        return self.binding.path

    @property
    def query(self) -> QueryT | None:
        return self.binding.query

    @property
    def boundary_decisions(self) -> tuple[AuthorizationDecision, ...]:
        return self.binding.boundary_decisions

    def require_identity(self) -> IdentityT:
        identity = self.identity
        if identity is None:
            raise RequestBindingError("Request identity was required but not bound.")
        return identity

    def require_path(self) -> PathT:
        path = self.path
        if path is None:
            raise RequestBindingError("Request path input was required but not bound.")
        return path

    def require_query(self) -> QueryT:
        query = self.query
        if query is None:
            raise RequestBindingError("Request query input was required but not bound.")
        return query

    def require_payload(self) -> PayloadT:
        payload = self.binding.payload
        if payload is None:
            raise RequestBindingError("Request payload was required but not bound.")
        return payload

    def payload_input(self) -> Mapping[str, object]:
        payload = self.binding.payload
        if payload is None:
            return {}
        if isinstance(payload, Mapping):
            return cast(Mapping[str, object], payload)
        if hasattr(payload, "model_dump"):
            return cast(Mapping[str, object], cast(Any, payload).model_dump(exclude_unset=True))
        raise RequestBindingError("Request payload could not be lowered into a mapping.")

    def query_input(self) -> Mapping[str, object]:
        query = self.query
        if query is None:
            return {}
        if isinstance(query, Mapping):
            return cast(Mapping[str, object], query)
        if hasattr(query, "model_dump"):
            return cast(Mapping[str, object], cast(Any, query).model_dump(exclude_unset=True))
        raise RequestBindingError("Request query could not be lowered into a mapping.")

    def require_normalized(self) -> NormalizedT:
        normalized = self.normalized()
        if normalized is None:
            raise RequestBindingError("Request normalized output was required but not produced.")
        return normalized


from backend_platform.requests.identity_contracts import (  # noqa: E402
    IdentityPathPayloadRequest,
    IdentityPathQueryPayloadRequest,
    IdentityPathQueryRequest,
    IdentityPathRequest,
    IdentityPayloadRequest,
    IdentityQueryPayloadRequest,
    IdentityQueryRequest,
    IdentityRequest,
)

__all__ = [
    "RequestOperationKind",
    "IdentityPathQueryPayloadRequest",
    "IdentityPathQueryRequest",
    "IdentityQueryRequest",
    "IdentityQueryPayloadRequest",
    "IdentityPathPayloadRequest",
    "IdentityPathRequest",
    "IdentityPayloadRequest",
    "IdentityRequest",
    "IdentityT",
    "NormalizedT",
    "PathT",
    "PayloadT",
    "QueryT",
    "RequestBindingState",
    "RequestContract",
]
