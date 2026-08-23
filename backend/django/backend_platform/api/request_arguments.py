"""Extract route, query, and payload arguments for request endpoints."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, TypeVar

from django.http import HttpRequest
from ninja import Query
from pydantic.fields import PydanticUndefined

from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.model_binding import RoutePathBinding
from backend_platform.requests import RequestContract

RequestT = TypeVar("RequestT", bound=RequestContract)


def extract_http_request(
    arguments: Mapping[str, object],
    *,
    view: Callable[..., Any],
) -> HttpRequest:
    request = arguments.get("request")
    if not isinstance(request, HttpRequest):
        raise PlatformDeclarationError(
            "Request action views must declare a Django HttpRequest parameter named 'request'.",
            code="request_action_missing_http_request",
            detail={"view": view.__qualname__},
        )
    return request


def extract_payload(
    arguments: Mapping[str, object],
    *,
    payload_arg: str | None,
) -> object | None:
    if payload_arg is None:
        return None
    return arguments.get(payload_arg)


def extract_route_source(
    arguments: Mapping[str, object],
    *,
    request_type: type[RequestT],
) -> Mapping[str, object] | None:
    route_names = route_param_names(request_type)
    if not route_names:
        return None
    return {key: value for key, value in arguments.items() if key in route_names}


def extract_query(
    arguments: Mapping[str, object],
    *,
    request_type: type[RequestT],
    payload_arg: str | None,
) -> Mapping[str, object] | None:
    query_type = request_type.declared_query_type()
    if query_type is None:
        return None
    route_names = set(route_param_names(request_type))
    query: dict[str, object] = {}
    for field_name in getattr(query_type, "model_fields", {}):
        if field_name in route_names or field_name == "request" or field_name == payload_arg:
            continue
        if field_name in arguments:
            value = arguments[field_name]
            if value is None:
                continue
            query[field_name] = value
    return query or None


def route_param_names(request_type: type[RequestT]) -> tuple[str, ...]:
    path_binding = request_type.declared_path_binding()
    if not isinstance(path_binding, RoutePathBinding):
        return ()
    discovered: list[str] = []
    for step in path_binding.steps:
        if step.route_param not in discovered:
            discovered.append(step.route_param)
    return tuple(discovered)


def query_parameter_specs(query_type: type[object] | None) -> tuple[dict[str, object], ...]:
    if query_type is None:
        return ()
    model_fields = getattr(query_type, "model_fields", None)
    if not isinstance(model_fields, dict):
        raise PlatformDeclarationError(
            "Request query_contract must declare pydantic model_fields.",
            code="invalid_request_query_contract",
            detail={"query_type": getattr(query_type, "__name__", repr(query_type))},
        )
    specs: list[dict[str, object]] = []
    for field_name, field in model_fields.items():
        annotation = getattr(field, "annotation", object | None)
        annotation_name = f"_query_{field_name}_type"
        default_name = f"_query_{field_name}_default"
        raw_default = getattr(field, "default", PydanticUndefined)
        default_factory = getattr(field, "default_factory", None)
        default = raw_default
        if default is PydanticUndefined and default_factory is not None:
            default = Query(default_factory=default_factory)
        elif default is not PydanticUndefined:
            default = Query(default=default)
        has_default = default is not PydanticUndefined
        signature = (
            f"{field_name}: {annotation_name} = {default_name}"
            if has_default
            else f"{field_name}: {annotation_name}"
        )
        specs.append(
            {
                "name": field_name,
                "annotation": annotation,
                "annotation_name": annotation_name,
                "default": default,
                "default_name": default_name if has_default else None,
                "raw_default": raw_default,
                "signature": signature,
            }
        )
    return tuple(specs)


def filter_none_query_values(**kwargs: object) -> Mapping[str, object] | None:
    filtered = {key: value for key, value in kwargs.items() if value is not None}
    return filtered or None


__all__ = [
    "extract_http_request",
    "extract_payload",
    "extract_query",
    "extract_route_source",
    "filter_none_query_values",
    "query_parameter_specs",
    "route_param_names",
]
