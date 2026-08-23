"""Build and register Django Ninja endpoints for typed requests."""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, TypeVar, cast

from django.http import HttpRequest
from ninja import Body

from backend_platform.api.provenance import capture_declaration_source
from backend_platform.api.request_arguments import (
    filter_none_query_values,
)
from backend_platform.api.request_arguments import (
    query_parameter_specs as describe_query_parameters,
)
from backend_platform.api.request_arguments import (
    route_param_names as declared_route_param_names,
)
from backend_platform.api.request_binding import route_request_collection, route_request_resource
from backend_platform.requests import RequestContract

RequestT = TypeVar("RequestT", bound=RequestContract)
ResourceT = TypeVar("ResourceT")
IdentityT = TypeVar("IdentityT")
_REQUEST_ENDPOINT_CONTRACT_ATTR = "__request_endpoint_contract__"


@dataclass(frozen=True, slots=True)
class RequestEndpointContract:
    request_type: type[RequestContract]
    controller_name: str
    is_collection: bool


def request_resource_endpoint(
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
    name: str | None = None,
) -> Callable[..., ResourceT]:
    return _build_request_endpoint(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_type=payload_type or request_type.declared_payload_type(),
        query_type=request_type.declared_query_type(),
        payload_arg=payload_arg,
        name=name,
        is_collection=False,
    )


def define_request_resource_endpoint(
    router: Any,
    *,
    method: str,
    path: str,
    request_type: type[RequestT],
    controller: Callable[[RequestT], ResourceT],
    response: object | None,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
    name: str | None = None,
) -> Any:
    from backend_platform.api.endpoints import define_http_endpoint

    declaration_source = capture_declaration_source()
    endpoint = request_resource_endpoint(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_type=payload_type,
        payload_arg=payload_arg,
        name=name,
    )
    return define_http_endpoint(
        router,
        method=method,
        path=path,
        endpoint=endpoint,
        response=response,
        source=declaration_source,
    )


def define_request_collection_endpoint(
    router: Any,
    *,
    method: str,
    path: str,
    request_type: type[RequestT],
    controller: Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]],
    response: object | None,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
    name: str | None = None,
) -> Any:
    from backend_platform.api.endpoints import define_http_endpoint

    declaration_source = capture_declaration_source()
    endpoint = request_collection_endpoint(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_type=payload_type,
        payload_arg=payload_arg,
        name=name,
    )
    return define_http_endpoint(
        router,
        method=method,
        path=path,
        endpoint=endpoint,
        response=response,
        source=declaration_source,
    )


def define_form_request_endpoint(
    router: Any,
    *,
    method: str,
    path: str,
    endpoint: Callable[..., Any],
    response: object | None,
) -> Any:
    from backend_platform.api.endpoints import define_http_endpoint

    declaration_source = capture_declaration_source()
    return define_http_endpoint(
        router,
        method=method,
        path=path,
        endpoint=endpoint,
        response=response,
        source=declaration_source,
    )


def request_collection_endpoint(
    request_type: type[RequestT],
    controller: Callable[[RequestT], tuple[ResourceT, ...] | list[ResourceT]],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None = None,
    payload_type: type[object] | None = None,
    payload_arg: str = "data",
    name: str | None = None,
) -> Callable[..., list[ResourceT]]:
    return _build_request_endpoint(
        request_type,
        controller,
        identity_resolver=identity_resolver,
        payload_type=payload_type or request_type.declared_payload_type(),
        query_type=request_type.declared_query_type(),
        payload_arg=payload_arg,
        name=name,
        is_collection=True,
    )


def _build_request_endpoint(
    request_type: type[RequestT],
    controller: Callable[[RequestT], Any],
    *,
    identity_resolver: Callable[[HttpRequest], IdentityT] | None,
    payload_type: type[object] | None,
    query_type: type[object] | None,
    payload_arg: str,
    name: str | None,
    is_collection: bool,
) -> Callable[..., Any]:
    route_param_names = declared_route_param_names(request_type)
    query_parameter_specs = describe_query_parameters(query_type)

    def _invoke_endpoint(
        request: HttpRequest,
        *,
        payload: object | None = None,
        query: object | None = None,
        route_source: Mapping[str, object] | None = None,
    ) -> Any:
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

    function_name = name or controller.__name__
    parameter_segments = ["request: HttpRequest"]
    for route_param_name in route_param_names:
        parameter_segments.append(f"{route_param_name}: str")
    query_values: list[str] = []
    for query_parameter in query_parameter_specs:
        parameter_segments.append(cast(str, query_parameter["signature"]))
        query_values.append(f"{query_parameter['name']}={query_parameter['name']}")
    if payload_type is not None:
        parameter_segments.append(f"{payload_arg}: _raw_payload_type = None")

    route_source_expression = (
        "{"
        + ", ".join(
            f"'{route_param_name}': {route_param_name}" for route_param_name in route_param_names
        )
        + "}"
        if route_param_names
        else "None"
    )
    payload_expression = payload_arg if payload_type is not None else "None"
    query_expression = (
        "filter_none_query_values(" + ", ".join(query_values) + ")"
        if query_type is not None
        else "None"
    )

    source = (
        f"def {function_name}({', '.join(parameter_segments)}):\n"
        f"    return _invoke_endpoint(request, payload={payload_expression}, query={query_expression}, route_source={route_source_expression})\n"
    )
    raw_payload_type = (
        Body[payload_type | None] if payload_type is not None else Body[object | None]
    )
    namespace: dict[str, object] = {
        "HttpRequest": HttpRequest,
        "Body": Body,
        "_invoke_endpoint": _invoke_endpoint,
        "filter_none_query_values": filter_none_query_values,
        "_raw_payload_type": raw_payload_type,
    }
    for query_parameter in query_parameter_specs:
        annotation_name = cast(str, query_parameter["annotation_name"])
        namespace[annotation_name] = query_parameter["annotation"]
        default_name = cast(str | None, query_parameter["default_name"])
        if default_name is not None:
            namespace[default_name] = query_parameter["default"]
    exec(source, namespace)
    endpoint = cast(Callable[..., Any], namespace[function_name])
    endpoint.__module__ = controller.__module__
    endpoint.__qualname__ = function_name
    setattr(
        endpoint,
        _REQUEST_ENDPOINT_CONTRACT_ATTR,
        RequestEndpointContract(
            request_type=request_type,
            controller_name=f"{controller.__module__}.{getattr(controller, '__qualname__', controller.__name__)}",
            is_collection=is_collection,
        ),
    )
    annotations: dict[str, object] = {"request": HttpRequest}
    for route_param_name in route_param_names:
        annotations[route_param_name] = str
    for query_parameter in query_parameter_specs:
        annotations[cast(str, query_parameter["name"])] = query_parameter["annotation"]
    if payload_type is not None:
        annotations[payload_arg] = raw_payload_type
    endpoint.__annotations__ = annotations
    signature_parameters: list[inspect.Parameter] = [
        inspect.Parameter(
            "request",
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            annotation=HttpRequest,
        )
    ]
    for route_param_name in route_param_names:
        signature_parameters.append(
            inspect.Parameter(
                route_param_name,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=str,
            )
        )
    for query_parameter in query_parameter_specs:
        signature_parameters.append(
            inspect.Parameter(
                cast(str, query_parameter["name"]),
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=query_parameter["annotation"],
                default=(
                    inspect.Parameter.empty
                    if query_parameter["default_name"] is None
                    else query_parameter["default"]
                ),
            )
        )
    if payload_type is not None:
        signature_parameters.append(
            inspect.Parameter(
                payload_arg,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=raw_payload_type,
                default=None,
            )
        )
    endpoint.__signature__ = inspect.Signature(parameters=signature_parameters)
    return endpoint


__all__ = [
    "RequestEndpointContract",
    "define_form_request_endpoint",
    "define_request_collection_endpoint",
    "define_request_resource_endpoint",
    "request_collection_endpoint",
    "request_resource_endpoint",
]
