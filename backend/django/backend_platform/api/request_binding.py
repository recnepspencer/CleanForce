"""Bind Django route inputs into typed request contracts."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypeVar

from django.http import HttpRequest

from backend_platform.api.errors import BadRequestError, PlatformDeclarationError
from backend_platform.api.model_binding import RoutePathBinding
from backend_platform.requests import RequestContract, build_request

RequestT = TypeVar("RequestT", bound=RequestContract)
ResourceT = TypeVar("ResourceT")
IdentityT = TypeVar("IdentityT")
PathT = TypeVar("PathT")
QueryT = TypeVar("QueryT")
PayloadT = TypeVar("PayloadT")


def _build_route_request(
    request: HttpRequest,
    request_type: type[RequestT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> RequestT:
    return build_request(
        request_type,
        request,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params,
        query=query,
        payload=payload,
    )


def _route_params_from_source(
    request_type: type[RequestT],
    route_source: Mapping[str, object],
) -> Mapping[str, str]:
    path_binding = request_type.declared_path_binding()
    if not isinstance(path_binding, RoutePathBinding):
        raise PlatformDeclarationError(
            "route_source may only be used with requests that declare path_binding.",
            code="route_source_requires_path_binding",
            detail={"request_type": request_type.__name__},
        )
    resolved: dict[str, str] = {}
    for step in path_binding.steps:
        route_param = step.route_param
        if route_param not in route_source:
            raise BadRequestError(
                f"Route source is missing required route parameter '{route_param}'.",
                code="missing_route_source_param",
                detail={
                    "request_type": request_type.__name__,
                    "route_param": route_param,
                },
            )
        raw_value = route_source[route_param]
        if raw_value is None:
            raise PlatformDeclarationError(
                f"Route source value for '{route_param}' must be coercible to a string.",
                code="invalid_route_source_param",
                detail={
                    "request_type": request_type.__name__,
                    "route_param": route_param,
                    "value_type": type(raw_value).__name__,
                },
            )
        resolved[route_param] = str(raw_value)
    return resolved


def route_request_resource(
    request: HttpRequest,
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    route_source: Mapping[str, object] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> ResourceT:
    if route_params is not None and route_source is not None:
        raise PlatformDeclarationError(
            "Provide route_params or route_source, not both.",
            code="ambiguous_route_request_params",
            detail={"request_type": request_type.__name__},
        )
    request_object = _build_route_request(
        request,
        request_type,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params
        or (
            _route_params_from_source(request_type, route_source)
            if route_source is not None
            else None
        ),
        query=query,
        payload=payload,
    )
    return controller(request_object)


def route_query_request_resource(
    request: HttpRequest,
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    route_source: Mapping[str, object] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> ResourceT:
    return route_request_resource(
        request,
        request_type,
        controller,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params,
        route_source=route_source,
        query=query,
        payload=payload,
    )


def route_form_request_resource(
    request: HttpRequest,
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    route_source: Mapping[str, object] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> ResourceT:
    return route_request_resource(
        request,
        request_type,
        controller,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params,
        route_source=route_source,
        query=query,
        payload=payload,
    )


def route_request_collection(
    request: HttpRequest,
    request_type: type[RequestT],
    controller: Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    route_source: Mapping[str, object] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> list[ResourceT]:
    if route_params is not None and route_source is not None:
        raise PlatformDeclarationError(
            "Provide route_params or route_source, not both.",
            code="ambiguous_route_request_params",
            detail={"request_type": request_type.__name__},
        )
    request_object = _build_route_request(
        request,
        request_type,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params
        or (
            _route_params_from_source(request_type, route_source)
            if route_source is not None
            else None
        ),
        query=query,
        payload=payload,
    )
    return list(controller(request_object))


def route_query_request_collection(
    request: HttpRequest,
    request_type: type[RequestT],
    controller: Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    path: PathT | None = None,
    route_params: Mapping[str, str] | None = None,
    route_source: Mapping[str, object] | None = None,
    query: QueryT | None = None,
    payload: PayloadT | None = None,
) -> list[ResourceT]:
    return route_request_collection(
        request,
        request_type,
        controller,
        identity_resolver=identity_resolver,
        path=path,
        route_params=route_params,
        route_source=route_source,
        query=query,
        payload=payload,
    )


__all__ = [
    "route_form_request_resource",
    "route_query_request_collection",
    "route_query_request_resource",
    "route_request_collection",
    "route_request_resource",
]
