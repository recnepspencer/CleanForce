from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, Generic, TypeVar, cast, get_type_hints

from backend_platform.api.dependencies import dependency_registry
from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.realtime.requests import RealtimeSubscriptionRequestContract

RequestT = TypeVar("RequestT", bound=RealtimeSubscriptionRequestContract[Any, Any])


class RealtimeControllerActionDescriptor(Generic[RequestT]):
    def __init__(
        self,
        *,
        action: Callable[..., Any],
        request_type: type[RequestT],
    ) -> None:
        self.action = action
        self.request_type = request_type
        self.signature = inspect.signature(action)
        self.type_hints = get_type_hints(action, globalns=action.__globals__, include_extras=True)
        self.parameters = tuple(self.signature.parameters.values())
        self.request_param = self._resolve_request_param()
        self.dependency_params = tuple(
            parameter for parameter in self.parameters if parameter.name != self.request_param
        )
        self._validate_dependency_params()

    def invoke(self, request: RequestT) -> Any:
        args: list[object] = []
        for parameter in self.parameters:
            if parameter.name == self.request_param:
                args.append(request)
                continue
            annotation = cast(type[Any], self.type_hints[parameter.name])
            args.append(dependency_registry.resolve(annotation))
        return self.action(*args)

    def _resolve_request_param(self) -> str:
        resolved_name: str | None = None
        for parameter in self.parameters:
            annotation = self.type_hints.get(parameter.name)
            if (
                isinstance(annotation, type)
                and issubclass(annotation, RealtimeSubscriptionRequestContract)
                and issubclass(self.request_type, annotation)
            ):
                if resolved_name is not None:
                    raise PlatformDeclarationError(
                        "Realtime controller actions may declare only one request parameter.",
                        code="realtime_controller_duplicate_request_parameter",
                        detail={"action": self.action.__qualname__},
                    )
                resolved_name = parameter.name
                continue
            if annotation is None:
                raise PlatformDeclarationError(
                    "Realtime controller action parameters must use concrete type annotations.",
                    code="realtime_controller_invalid_parameter_annotation",
                    detail={
                        "action": self.action.__qualname__,
                        "parameter": parameter.name,
                    },
                )
        if resolved_name is None:
            raise PlatformDeclarationError(
                "Realtime controller actions must declare the request type explicitly.",
                code="realtime_controller_request_type_missing",
                detail={
                    "action": self.action.__qualname__,
                    "request_type": self.request_type.__name__,
                },
            )
        return resolved_name

    def _validate_dependency_params(self) -> None:
        for parameter in self.dependency_params:
            annotation = cast(type[Any], self.type_hints[parameter.name])
            dependency_registry.validate_resolvable(annotation)


def controller_subscription_action(
    request_type: type[RequestT],
) -> Callable[[Callable[..., Any]], RealtimeControllerActionDescriptor[RequestT]]:
    def decorator(action: Callable[..., Any]) -> RealtimeControllerActionDescriptor[RequestT]:
        return RealtimeControllerActionDescriptor(
            action=action,
            request_type=request_type,
        )

    return decorator


__all__ = [
    "RealtimeControllerActionDescriptor",
    "controller_subscription_action",
]
