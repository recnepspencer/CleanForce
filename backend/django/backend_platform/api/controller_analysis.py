"""Controller annotation and return-contract analysis."""

from __future__ import annotations

import inspect
import types
from collections.abc import Callable
from typing import Any, TypeVar, Union, cast, get_args, get_origin, get_type_hints

from django.utils.module_loading import import_string
from ninja.responses import Status

from backend_platform.api.controller_contracts import ControllerInvocationPlanContract
from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.response_artifacts import (
    FileResponseArtifact,
    NoContentResponseArtifact,
    OptionalResourceResponseArtifact,
)
from backend_platform.operations.contracts import OperationResult
from backend_platform.requests import RequestContract
from backend_platform.resources import ResourceContract

RequestT = TypeVar("RequestT", bound=RequestContract)


def resolve_action_type_hints(
    action: Callable[..., Any],
    *,
    request_type: type[RequestT],
    payload_type: type[object] | None,
) -> dict[str, Any]:
    localns: dict[str, object] = {
        request_type.__name__: request_type,
    }
    closure_vars = inspect.getclosurevars(action)
    localns.update(closure_vars.nonlocals)
    if payload_type is not None:
        localns[payload_type.__name__] = payload_type
    return get_type_hints(
        action,
        globalns=action.__globals__,
        localns=localns,
        include_extras=True,
    )


def is_request_annotation(annotation: object, request_type: type[RequestT]) -> bool:
    return (
        isinstance(annotation, type)
        and issubclass(annotation, RequestContract)
        and issubclass(
            request_type,
            annotation,
        )
    )


def infer_request_type_from_action(
    action: Callable[..., Any],
) -> type[RequestContract[Any, Any, Any, Any, Any]]:
    hints = get_type_hints(
        action,
        globalns=action.__globals__,
        include_extras=True,
    )
    discovered: list[type[RequestContract[Any, Any, Any, Any, Any]]] = []
    for parameter in inspect.signature(action).parameters.values():
        annotation = hints.get(parameter.name)
        if isinstance(annotation, type) and issubclass(annotation, RequestContract):
            discovered.append(annotation)
    if len(discovered) != 1:
        raise PlatformDeclarationError(
            "controller_action() requires exactly one request-typed parameter when request_type is omitted.",
            code="controller_action_request_type_inference_failed",
            detail={
                "action": action.__qualname__,
                "discovered_request_types": tuple(type_name(value) for value in discovered),
            },
        )
    return discovered[0]


def annotation_type_name(annotation: object) -> str | None:
    if isinstance(annotation, type):
        return type_name(annotation)
    return None


def resolve_return_contract(
    annotation: object,
) -> tuple[str, type[ResourceContract[Any]] | None]:
    if isinstance(annotation, type):
        if issubclass(annotation, ResourceContract):
            return "resource", cast(type[ResourceContract[Any]], annotation)
        if issubclass(annotation, NoContentResponseArtifact):
            return "no_content", None
        if issubclass(annotation, FileResponseArtifact):
            return "file", None
        return "invalid", None
    origin = get_origin(annotation)
    if origin is OptionalResourceResponseArtifact:
        args = get_args(annotation)
        if args and isinstance(args[0], type) and issubclass(args[0], ResourceContract):
            return "optional_resource", cast(type[ResourceContract[Any]], args[0])
        return "invalid", None
    if origin in {types.UnionType, Union}:
        args = get_args(annotation)
        non_none_args = tuple(arg for arg in args if arg is not type(None))
        if len(args) == 2 and len(non_none_args) == 1:
            inner = non_none_args[0]
            if isinstance(inner, type) and issubclass(inner, ResourceContract):
                return "optional_resource_invalid", cast(type[ResourceContract[Any]], inner)
    if origin in {list, tuple}:
        args = get_args(annotation)
        if args and isinstance(args[0], type) and issubclass(args[0], ResourceContract):
            return "collection", cast(type[ResourceContract[Any]], args[0])
    if origin is Status:
        args = get_args(annotation)
        if args:
            payload_annotation = args[0]
            payload_origin = get_origin(payload_annotation)
            if isinstance(payload_annotation, type) and issubclass(
                payload_annotation, ResourceContract
            ):
                return "status_resource", cast(type[ResourceContract[Any]], payload_annotation)
            if payload_origin in {list, tuple}:
                payload_args = get_args(payload_annotation)
                if (
                    payload_args
                    and isinstance(payload_args[0], type)
                    and issubclass(payload_args[0], ResourceContract)
                ):
                    return "status_collection", cast(type[ResourceContract[Any]], payload_args[0])
    if origin is OperationResult:
        args = get_args(annotation)
        if args:
            payload_annotation = args[0]
            payload_origin = get_origin(payload_annotation)
            if isinstance(payload_annotation, type) and issubclass(
                payload_annotation, ResourceContract
            ):
                return "operation", cast(type[ResourceContract[Any]], payload_annotation)
            if payload_origin in {list, tuple}:
                payload_args = get_args(payload_annotation)
                if (
                    payload_args
                    and isinstance(payload_args[0], type)
                    and issubclass(payload_args[0], ResourceContract)
                ):
                    return "operation", cast(type[ResourceContract[Any]], payload_args[0])
        return "operation", None
    return "invalid", None


def type_name(value: type[Any]) -> str:
    return f"{value.__module__}.{value.__name__}"


def validate_controller_request_type(
    action: Callable[..., Any],
    request_type: type[Any],
) -> None:
    if not isinstance(request_type, type) or not issubclass(request_type, RequestContract):
        raise PlatformDeclarationError(
            "controller_action() requires a RequestContract subclass.",
            code="controller_action_request_type_must_extend_request_contract",
            detail={
                "action": action.__qualname__,
                "request_type": annotation_type_name(request_type),
            },
        )


def resolve_controller_resource_type(controller: Any) -> type[object] | None:
    contract = getattr(controller, "__controller_contract__", None)
    if not isinstance(contract, ControllerInvocationPlanContract):
        raise PlatformDeclarationError(
            "define_resource_endpoint() requires a controller action descriptor with controller metadata.",
            code="endpoint_definition_requires_controller_descriptor",
            detail={"controller": getattr(controller, "__qualname__", repr(controller))},
        )
    type_name = contract.return_resource_type_name
    if type_name is None:
        return None
    return import_string(type_name)


__all__ = [
    "annotation_type_name",
    "infer_request_type_from_action",
    "is_request_annotation",
    "resolve_action_type_hints",
    "resolve_return_contract",
    "resolve_controller_resource_type",
    "type_name",
    "validate_controller_request_type",
]
