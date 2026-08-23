from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar, Generic, TypeVar

from django.http import HttpRequest
from pydantic import ConfigDict

from backend_platform.contracts import InputContract, StrictContract
from backend_platform.proof.contracts import ProofBoundControllerInput, ProofBoundIdentityContext
from backend_platform.realtime.auth import RealtimeConnectionContext

IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")


class RealtimeSubscriptionBindingState(StrictContract, Generic[IdentityT, PathT]):
    connection: RealtimeConnectionContext
    http_request: HttpRequest
    topic: str
    identity: IdentityT | None = None
    path: PathT | None = None

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
        arbitrary_types_allowed=True,
        validate_assignment=True,
    )


class RealtimeSubscriptionRequestContract(InputContract, Generic[IdentityT, PathT]):
    requires_identity: ClassVar[bool] = False
    requires_path: ClassVar[bool] = False
    identity_resolver: ClassVar[Callable[[HttpRequest], object] | None] = None
    identity_mapper: ClassVar[Callable[[RealtimeConnectionContext], object] | None] = None
    authority_name: ClassVar[str | None] = None

    binding: RealtimeSubscriptionBindingState[IdentityT, PathT]
    model_config = ConfigDict(ignored_types=(type,))

    @classmethod
    def from_binding(
        cls,
        binding: RealtimeSubscriptionBindingState[IdentityT, PathT],
    ) -> RealtimeSubscriptionRequestContract[IdentityT, PathT]:
        return cls(binding=binding)

    @classmethod
    def parse_topic_path(cls, topic: str) -> PathT | None:
        return None

    @classmethod
    def declared_identity_resolver(cls) -> Callable[[HttpRequest], object] | None:
        inherited = getattr(cls, "identity_resolver", None)
        return inherited if callable(inherited) else None

    @classmethod
    def declared_identity_mapper(
        cls,
    ) -> Callable[[RealtimeConnectionContext], object] | None:
        inherited = getattr(cls, "identity_mapper", None)
        return inherited if callable(inherited) else None

    @classmethod
    def bind_identity(cls, connection: RealtimeConnectionContext) -> IdentityT | None:
        identity_mapper = cls.declared_identity_mapper()
        if identity_mapper is not None:
            return identity_mapper(connection)  # type: ignore[return-value]
        identity_resolver = cls.declared_identity_resolver()
        if identity_resolver is not None:
            return identity_resolver(connection.request)  # type: ignore[return-value]
        if cls.requires_identity:
            return connection.identity  # type: ignore[return-value]
        return None

    @classmethod
    def validate_binding_state(
        cls,
        binding: RealtimeSubscriptionBindingState[IdentityT, PathT],
    ) -> tuple[dict[str, object], ...]:
        errors: list[dict[str, object]] = []
        if cls.requires_identity and binding.identity is None:
            errors.append({"loc": ("identity",), "msg": "Identity is required.", "type": "missing"})
        if cls.requires_path and binding.path is None:
            errors.append({"loc": ("path",), "msg": "Topic path is required.", "type": "missing"})
        return tuple(errors)

    @property
    def request(self) -> HttpRequest:
        return self.binding.http_request

    @property
    def connection(self) -> RealtimeConnectionContext:
        return self.binding.connection

    @property
    def boundary_decisions(self) -> tuple[object, ...]:
        return self.binding.connection.boundary_decisions

    @property
    def topic(self) -> str:
        return self.binding.topic

    @property
    def identity(self) -> IdentityT | None:
        return self.binding.identity

    @property
    def path(self) -> PathT | None:
        return self.binding.path

    def require_identity(self) -> IdentityT:
        identity = self.identity
        if identity is None:
            raise ValueError("Realtime request identity was required but not bound.")
        return identity

    def require_path(self) -> PathT:
        path = self.path
        if path is None:
            raise ValueError("Realtime topic path was required but not bound.")
        return path

    def build_identity_context(self) -> ProofBoundIdentityContext[IdentityT]:
        return ProofBoundIdentityContext(
            identity=self.require_identity(),
            boundary_decisions=self.boundary_decisions,
        )

    def build_path_input(self) -> ProofBoundControllerInput[IdentityT, PathT]:
        return ProofBoundControllerInput(
            identity=self.require_identity(),
            payload=self.require_path(),
            boundary_decisions=self.boundary_decisions,
        )


class RealtimeIdentityPathRequest(
    RealtimeSubscriptionRequestContract[IdentityT, PathT],
    Generic[IdentityT, PathT],
):
    requires_identity: ClassVar[bool] = True
    requires_path: ClassVar[bool] = True

    @property
    def actor(self) -> IdentityT:
        return self.require_identity()

    @property
    def route(self) -> PathT:
        return self.require_path()


def build_realtime_subscription_request(
    request_type: type[RealtimeSubscriptionRequestContract[IdentityT, PathT]],
    connection: RealtimeConnectionContext,
    *,
    topic: str,
) -> RealtimeSubscriptionRequestContract[IdentityT, PathT]:
    identity = request_type.bind_identity(connection)
    path = request_type.parse_topic_path(topic)
    binding = RealtimeSubscriptionBindingState[IdentityT, PathT](
        connection=connection,
        http_request=connection.request,
        topic=topic,
        identity=identity,
        path=path,
    )
    errors = request_type.validate_binding_state(binding)
    if errors:
        raise ValueError(errors[0]["msg"])
    return request_type.from_binding(binding)


__all__ = [
    "IdentityT",
    "PathT",
    "RealtimeIdentityPathRequest",
    "RealtimeSubscriptionBindingState",
    "RealtimeSubscriptionRequestContract",
    "build_realtime_subscription_request",
]
