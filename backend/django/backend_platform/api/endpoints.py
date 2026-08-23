from __future__ import annotations

from enum import StrEnum
from typing import Any, cast

from django.utils.module_loading import import_string
from ninja import Router

from backend_platform.api.controllers import (
    ControllerActionDescriptor,
    ControllerInvocationPlanContract,
)
from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.provenance import DeclarationSource, capture_declaration_source
from backend_platform.api.routing import declare_route
from backend_platform.api.transport import operation_response_contract


class EndpointStatusPolicy(StrEnum):
    DEFAULT = "default"
    CREATED = "created"
    ACCEPTED = "accepted"


def define_resource_endpoint(
    router: Router,
    *,
    method: str,
    path: str,
    controller: ControllerActionDescriptor[Any] | Any,
    status_policy: EndpointStatusPolicy | str = EndpointStatusPolicy.DEFAULT,
    response: object | None = None,
    source: DeclarationSource | None = None,
) -> Any:
    resolved_status_policy = EndpointStatusPolicy(status_policy)
    resolved_response = response or _derive_endpoint_response(
        controller=controller,
        status_policy=resolved_status_policy,
    )
    declaration_source = source or capture_declaration_source()
    return declare_route(
        router,
        method=method.upper(),  # type: ignore[arg-type]
        path=path,
        controller=controller,
        response_contract=resolved_response,
        status_policy=resolved_status_policy.value,
        source_file=declaration_source.file_path,
        source_line=declaration_source.line_number,
    )


def define_http_endpoint(
    router: Router,
    *,
    method: str,
    path: str,
    endpoint: Any,
    response: object | None = None,
    source: DeclarationSource | None = None,
) -> Any:
    declaration_source = source or capture_declaration_source()
    return declare_route(
        router,
        method=method.upper(),  # type: ignore[arg-type]
        path=path,
        controller=endpoint,
        response_contract=response,
        status_policy=EndpointStatusPolicy.DEFAULT.value,
        source_file=declaration_source.file_path,
        source_line=declaration_source.line_number,
    )


def controller_response_contract(
    controller: ControllerActionDescriptor[Any] | Any,
    *,
    status_policy: EndpointStatusPolicy | str = EndpointStatusPolicy.DEFAULT,
) -> object | None:
    return _derive_endpoint_response(
        controller=controller,
        status_policy=EndpointStatusPolicy(status_policy),
    )


def _derive_endpoint_response(
    *,
    controller: ControllerActionDescriptor[Any] | Any,
    status_policy: EndpointStatusPolicy,
) -> object:
    contract = getattr(controller, "__controller_contract__", None)
    if not isinstance(contract, ControllerInvocationPlanContract):
        raise PlatformDeclarationError(
            "define_resource_endpoint() requires a controller action descriptor with controller metadata.",
            code="endpoint_definition_requires_controller_descriptor",
            detail={"controller": getattr(controller, "__qualname__", repr(controller))},
        )
    resource_type = _resolve_resource_type(contract)
    if contract.return_kind == "resource":
        if resource_type is None:
            raise _missing_resource_type_error(contract)
        return resource_type
    if contract.return_kind == "collection":
        if resource_type is None:
            raise _missing_resource_type_error(contract)
        return list[resource_type]
    if contract.return_kind == "status_resource":
        if resource_type is None:
            raise _missing_resource_type_error(contract)
        if status_policy is EndpointStatusPolicy.CREATED:
            return operation_response_contract(
                resource_type,
                include_ok=False,
                include_accepted=False,
            )
        if status_policy is EndpointStatusPolicy.ACCEPTED:
            return operation_response_contract(
                resource_type,
                include_ok=False,
                include_created=False,
            )
        return resource_type
    if contract.return_kind == "status_collection":
        if resource_type is None:
            raise _missing_resource_type_error(contract)
        collection_type = list[resource_type]
        if status_policy is EndpointStatusPolicy.CREATED:
            return operation_response_contract(
                collection_type,
                include_ok=False,
                include_accepted=False,
            )
        if status_policy is EndpointStatusPolicy.ACCEPTED:
            return operation_response_contract(
                collection_type,
                include_ok=False,
                include_created=False,
            )
        return collection_type
    if contract.return_kind == "optional_resource":
        if resource_type is None:
            raise _missing_resource_type_error(contract)
        return {200: resource_type, 204: None}
    if contract.return_kind == "no_content":
        return {204: None}
    if contract.return_kind == "file":
        return None
    raise PlatformDeclarationError(
        "define_resource_endpoint() could not derive a response contract for the controller return kind.",
        code="endpoint_definition_unsupported_return_kind",
        detail={
            "controller": contract.action_name,
            "return_kind": contract.return_kind,
        },
    )


def _resolve_resource_type(
    contract: ControllerInvocationPlanContract,
) -> type[object] | None:
    type_name = contract.return_resource_type_name
    if type_name is None:
        return None
    return cast(type[object], import_string(type_name))


def _missing_resource_type_error(
    contract: ControllerInvocationPlanContract,
) -> PlatformDeclarationError:
    return PlatformDeclarationError(
        "Controller endpoint derivation requires a canonical resource return type.",
        code="endpoint_definition_missing_resource_type",
        detail={
            "controller": contract.action_name,
            "return_kind": contract.return_kind,
        },
    )


__all__ = [
    "EndpointStatusPolicy",
    "controller_response_contract",
    "define_http_endpoint",
    "define_resource_endpoint",
]
