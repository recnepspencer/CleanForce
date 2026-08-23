"""Public controller decorators and contracts."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, Generic, TypeVar, cast

from django.http import HttpRequest

from backend_platform.api.controller_analysis import (
    infer_request_type_from_action,
    resolve_action_type_hints,
    resolve_return_contract,
    validate_controller_request_type,
)
from backend_platform.api.controller_contracts import (
    ControllerDependencyParameterContract,
    ControllerInvocationPlanContract,
    ControllerModelParameterContract,
)
from backend_platform.api.controller_invocation import ControllerInvocationPlan
from backend_platform.api.requests import request_collection_endpoint, request_resource_endpoint
from backend_platform.requests import RequestContract

RequestT = TypeVar("RequestT", bound=RequestContract)
ResourceT = TypeVar("ResourceT")
IdentityT = TypeVar("IdentityT")


class ControllerActionDescriptor(Generic[RequestT]):
    def __init__(
        self,
        *,
        endpoint: Callable[..., Any],
        action: Callable[..., Any],
        request_type: type[RequestT],
        invocation_plan: ControllerInvocationPlan[RequestT],
    ) -> None:
        self._endpoint = endpoint
        self.__controller_action__ = action
        self.__controller_request_type__ = request_type
        self.__controller_invocation_plan__ = invocation_plan
        self.__controller_contract__ = invocation_plan.contract
        self.__name__ = getattr(endpoint, "__name__", action.__name__)
        self.__qualname__ = getattr(endpoint, "__qualname__", action.__qualname__)
        self.__module__ = getattr(endpoint, "__module__", action.__module__)
        self.__doc__ = action.__doc__
        self.__signature__ = inspect.signature(endpoint)
        self.__annotations__ = getattr(endpoint, "__annotations__", {})

    def __call__(self, *args: object, **kwargs: object) -> Any:
        return self._endpoint(*args, **kwargs)


def controller_resource_action(
    request_type: type[RequestT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
) -> Callable[[Callable[..., ResourceT]], ControllerActionDescriptor[RequestT]]:
    return controller_action(
        request_type,
        identity_resolver=identity_resolver,
        payload_type=payload_type,
        payload_arg=payload_arg,
    )


def controller_action(
    request_type: type[RequestT] | None = None,
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str | None = None,
) -> Callable[[Callable[..., ResourceT]], ControllerActionDescriptor[RequestT]]:
    def decorator(action: Callable[..., ResourceT]) -> ControllerActionDescriptor[RequestT]:
        resolved_request_type = request_type or infer_request_type_from_action(action)
        validate_controller_request_type(action, resolved_request_type)
        resolved_identity_resolver = identity_resolver or cast(
            Callable[[HttpRequest], IdentityT] | None,
            resolved_request_type.declared_identity_resolver(),
        )
        resolved_payload_type = payload_type or resolved_request_type.declared_payload_type()
        resolved_payload_arg = payload_arg or resolved_request_type.declared_payload_arg()
        return_kind, _ = resolve_return_contract(
            resolve_action_type_hints(
                action,
                request_type=resolved_request_type,
                payload_type=resolved_payload_type,
            ).get("return"),
        )
        action_kind = (
            "collection" if return_kind in {"collection", "status_collection"} else "resource"
        )
        plan = ControllerInvocationPlan(
            action=action,
            request_type=resolved_request_type,
            payload_type=resolved_payload_type,
            payload_arg=resolved_payload_arg,
            action_kind=action_kind,
        )
        endpoint_builder = (
            request_collection_endpoint
            if action_kind == "collection"
            else request_resource_endpoint
        )
        endpoint = endpoint_builder(
            resolved_request_type,
            plan.invoke,
            identity_resolver=resolved_identity_resolver,
            payload_type=resolved_payload_type,
            payload_arg=resolved_payload_arg,
            name=action.__name__,
        )
        return ControllerActionDescriptor(
            endpoint=endpoint,
            action=action,
            request_type=resolved_request_type,
            invocation_plan=plan,
        )

    return decorator


def controller_collection_action(
    request_type: type[RequestT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
) -> Callable[
    [Callable[..., tuple[ResourceT, ...] | list[ResourceT]]],
    ControllerActionDescriptor[RequestT],
]:
    return cast(
        Callable[
            [Callable[..., tuple[ResourceT, ...] | list[ResourceT]]],
            ControllerActionDescriptor[RequestT],
        ],
        controller_action(
            request_type,
            identity_resolver=identity_resolver,
            payload_type=payload_type,
            payload_arg=payload_arg,
        ),
    )


__all__ = [
    "ControllerActionDescriptor",
    "ControllerDependencyParameterContract",
    "ControllerModelParameterContract",
    "ControllerInvocationPlan",
    "ControllerInvocationPlanContract",
    "controller_action",
    "controller_collection_action",
    "controller_resource_action",
]
