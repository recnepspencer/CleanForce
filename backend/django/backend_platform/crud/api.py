from __future__ import annotations

import inspect
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import wraps
from typing import Any, Generic, TypeVar, get_type_hints

from ninja import Router
from ninja.responses import Status

from backend_platform.api import (
    collection_response,
    created_resource_response,
    define_http_endpoint,
    render_collection_response,
    render_created_resource_response,
    render_resource_response,
    resource_response,
)

ResponseT = TypeVar("ResponseT")


@dataclass(frozen=True)
class CrudCollectionRoute(Generic[ResponseT]):
    path: str
    resource_key: str
    handler: Callable[..., Iterable[ResponseT]]
    response: object


@dataclass(frozen=True)
class CrudMutationRoute(Generic[ResponseT]):
    path: str
    resource_key: str
    handler: Callable[..., ResponseT]
    response: object
    status_code: int = 200


@dataclass(frozen=True)
class CrudResourceDefinition:
    tag: str
    list_route: CrudCollectionRoute[Any] | None = None
    detail_route: CrudMutationRoute[Any] | None = None
    create_route: CrudMutationRoute[Any] | None = None
    update_route: CrudMutationRoute[Any] | None = None
    delete_route: CrudMutationRoute[Any] | None = None


def build_resource_router(definition: CrudResourceDefinition) -> Router:
    router = Router(tags=[definition.tag])
    if definition.list_route is not None:
        _register_collection_route(router, definition.list_route)
    if definition.detail_route is not None:
        _register_simple_route(router, "get", definition.detail_route)
    if definition.create_route is not None:
        _register_status_route(router, "post", definition.create_route)
    if definition.update_route is not None:
        _register_simple_route(router, "put", definition.update_route)
    if definition.delete_route is not None:
        _register_simple_route(router, "delete", definition.delete_route)
    return router


def _register_collection_route(router: Router, route: CrudCollectionRoute[Any]) -> None:
    handler = route.handler

    @wraps(handler)
    def list_endpoint(*args: object, **kwargs: object) -> list[Any]:
        return render_collection_response(
            collection_response(
                handler(*args, **kwargs),
                resource_key=route.resource_key,
            )
        )

    resolved_endpoint = _apply_resolved_signature(list_endpoint, handler)
    define_http_endpoint(
        router,
        method="get",
        path=route.path,
        endpoint=resolved_endpoint,
        response=route.response,
    )


def _register_status_route(
    router: Router,
    method: str,
    route: CrudMutationRoute[Any],
) -> None:
    handler = route.handler

    @wraps(handler)
    def status_endpoint(*args: object, **kwargs: object) -> Status[Any]:
        if route.status_code == 201:
            return render_created_resource_response(
                created_resource_response(
                    handler(*args, **kwargs),
                    resource_key=route.resource_key,
                )
            )
        return Status(route.status_code, handler(*args, **kwargs))

    resolved_endpoint = _apply_resolved_signature(status_endpoint, handler)
    define_http_endpoint(
        router,
        method=method,
        path=route.path,
        endpoint=resolved_endpoint,
        response=route.response,
    )


def _register_simple_route(
    router: Router,
    method: str,
    route: CrudMutationRoute[Any],
) -> None:
    handler = route.handler

    @wraps(handler)
    def endpoint(*args: object, **kwargs: object) -> Any:
        return render_resource_response(
            resource_response(
                handler(*args, **kwargs),
                resource_key=route.resource_key,
            )
        )

    resolved_endpoint = _apply_resolved_signature(endpoint, handler)
    define_http_endpoint(
        router,
        method=method,
        path=route.path,
        endpoint=resolved_endpoint,
        response=route.response,
    )


def _apply_resolved_signature(
    wrapper: Callable[..., object],
    handler: Callable[..., object],
) -> Callable[..., object]:
    resolved_annotations = get_type_hints(
        handler,
        globalns=getattr(handler, "__globals__", {}),
        localns=getattr(handler, "__globals__", {}),
    )
    signature = inspect.signature(handler)
    parameters = [
        parameter.replace(annotation=resolved_annotations.get(parameter.name, parameter.annotation))
        for parameter in signature.parameters.values()
    ]
    wrapper.__annotations__ = resolved_annotations
    wrapper.__signature__ = signature.replace(  # type: ignore[attr-defined]
        parameters=parameters,
        return_annotation=resolved_annotations.get("return", signature.return_annotation),
    )
    return wrapper
