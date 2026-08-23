"""Decorators that adapt existing views to typed request controllers."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from functools import wraps
from typing import Any, TypeVar, cast, get_type_hints

from django.http import HttpRequest

from backend_platform.api.request_arguments import (
    extract_http_request,
    extract_payload,
    extract_query,
    extract_route_source,
)
from backend_platform.api.request_binding import (
    route_form_request_resource,
    route_request_collection,
    route_request_resource,
)
from backend_platform.requests import RequestContract

RequestT = TypeVar("RequestT", bound=RequestContract)
ResourceT = TypeVar("ResourceT")
IdentityT = TypeVar("IdentityT")


def request_resource_action(
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_arg: str | None = None,
) -> Callable[[Callable[..., ResourceT]], Callable[..., ResourceT]]:
    return _request_action_decorator(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_arg=payload_arg,
        is_collection=False,
    )


def request_collection_action(
    request_type: type[RequestT],
    controller: Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_arg: str | None = None,
) -> Callable[[Callable[..., list[ResourceT]]], Callable[..., list[ResourceT]]]:
    return _request_action_decorator(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_arg=payload_arg,
        is_collection=True,
    )


def request_form_action(
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    payload_factory: Callable[[Mapping[str, object]], object | None],
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
) -> Callable[[Callable[..., ResourceT]], Callable[..., ResourceT]]:
    def decorator(view: Callable[..., ResourceT]) -> Callable[..., ResourceT]:
        signature = inspect.signature(view)
        resolved_annotations = get_type_hints(view, include_extras=True)

        @wraps(view)
        def wrapper(*args: object, **kwargs: object) -> ResourceT:
            bound = signature.bind(*args, **kwargs)
            arguments = dict(bound.arguments)
            request = extract_http_request(arguments, view=view)
            route_source = extract_route_source(arguments, request_type=request_type)
            query = extract_query(arguments, request_type=request_type, payload_arg=None)
            payload = payload_factory(arguments)
            return route_form_request_resource(
                request,
                request_type,
                controller,
                identity_resolver=identity_resolver,
                route_source=route_source,
                query=query,
                payload=payload,
            )

        wrapper.__annotations__ = resolved_annotations
        wrapper.__signature__ = signature
        return wrapper

    return decorator


def _request_action_decorator(
    request_type: type[RequestT],
    controller: Callable[[RequestT], Any],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None,
    payload_arg: str | None,
    is_collection: bool,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(view)
        resolved_annotations = get_type_hints(view, include_extras=True)

        @wraps(view)
        def wrapper(*args: object, **kwargs: object) -> Any:
            bound = signature.bind(*args, **kwargs)
            arguments = dict(bound.arguments)
            request = extract_http_request(arguments, view=view)
            payload = extract_payload(arguments, payload_arg=payload_arg)
            route_source = extract_route_source(arguments, request_type=request_type)
            query = extract_query(arguments, request_type=request_type, payload_arg=payload_arg)
            if is_collection:
                return route_request_collection(
                    request,
                    request_type,
                    cast(Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]], controller),
                    identity_resolver=identity_resolver,
                    route_source=route_source,
                    query=query,
                    payload=payload,
                )
            return route_request_resource(
                request,
                request_type,
                cast(Callable[[RequestT], ResourceT], controller),
                identity_resolver=identity_resolver,
                route_source=route_source,
                query=query,
                payload=payload,
            )

        wrapper.__annotations__ = resolved_annotations
        wrapper.__signature__ = signature
        return wrapper

    return decorator


__all__ = [
    "request_collection_action",
    "request_form_action",
    "request_resource_action",
]
