"""Direct startup checks for controller actions and injectable dependencies."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from django.core.checks import Error, Tags, register
from django.utils.module_loading import import_string

from backend_platform.api.controllers import ControllerInvocationPlanContract
from backend_platform.api.dependencies import (
    InjectableAnnotationKind,
    dependency_registry,
    describe_injectable,
)
from backend_platform.api.errors import PlatformConfigurationError
from backend_platform.requests import (
    GovernedAdminPathQueryRequest,
    GovernedAdminQueryCollectionRequest,
    GovernedAdminRequest,
    GovernedIdentityPathPayloadRequest,
    GovernedIdentityPathQueryRequest,
    GovernedIdentityPathRequest,
    GovernedIdentityQueryCollectionRequest,
    GovernedIdentityQueryRequest,
    GovernedIdentityRequest,
    RequestContract,
    RequestOperationKind,
)

from .common import (
    collect_controller_actions,
    collect_declared_injectables,
    is_test_only_import_failure,
)


def is_governed_query_request_type(
    request_type: type[RequestContract[Any, Any, Any, Any, Any]],
) -> bool:
    return issubclass(
        request_type,
        (
            GovernedIdentityRequest,
            GovernedIdentityPathRequest,
            GovernedIdentityPathPayloadRequest,
            GovernedIdentityQueryRequest,
            GovernedIdentityQueryCollectionRequest,
            GovernedIdentityPathQueryRequest,
            GovernedAdminRequest,
            GovernedAdminQueryCollectionRequest,
            GovernedAdminPathQueryRequest,
        ),
    )


def request_type_name_is_request_contract(type_name: str) -> bool:
    try:
        resolved = import_string(type_name)
    except Exception:
        return False
    return isinstance(resolved, type) and issubclass(resolved, RequestContract)


@register(Tags.compatibility)
def check_controller_action_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    actions, import_failures = collect_controller_actions(app_configs)
    for module_name, exc in import_failures:
        error_id = "backend_platform.E030"
        if (
            isinstance(exc, PlatformConfigurationError)
            and exc.code == "dependency_constructor_annotation_weak"
        ):
            error_id = "backend_platform.E053"
        errors.append(
            Error(
                f"Controller module '{module_name}' could not be imported during startup checks.",
                hint=str(exc),
                obj=module_name,
                id=error_id,
            )
        )
    for action in actions:
        contract = getattr(action, "__controller_contract__", None)
        if not isinstance(contract, ControllerInvocationPlanContract):
            errors.append(
                Error(
                    f"Controller action '{action.__module__}.{action.__qualname__}' is missing controller metadata.",
                    obj=action,
                    id="backend_platform.E024",
                )
            )
            continue
        invocation_plan = getattr(action, "__controller_invocation_plan__", None)
        if invocation_plan is None:
            errors.append(
                Error(
                    f"Controller action '{contract.action_name}' is missing an invocation plan.",
                    obj=action,
                    id="backend_platform.E027",
                )
            )
            continue
        if not contract.request_param:
            errors.append(
                Error(
                    f"Controller action '{contract.action_name}' must declare a request parameter.",
                    obj=action,
                    id="backend_platform.E025",
                )
            )
        if contract.action_kind not in {"resource", "collection"}:
            errors.append(
                Error(
                    f"Controller action '{contract.action_name}' declares unsupported action kind '{contract.action_kind}'.",
                    obj=action,
                    id="backend_platform.E026",
                )
            )
        if not request_type_name_is_request_contract(contract.request_type_name):
            errors.append(
                Error(
                    f"Controller action '{contract.action_name}' must use a RequestContract request type.",
                    hint="Use @controller_action() only with RequestContract subclasses. Keep feature-local request DTOs in explicit manual mode.",
                    obj=action,
                    id="backend_platform.E032",
                )
            )
        if contract.return_kind not in {
            "resource",
            "collection",
            "status_resource",
            "status_collection",
            "operation",
            "optional_resource",
            "no_content",
            "file",
        }:
            errors.append(
                Error(
                    f"Controller action '{contract.action_name}' declares unsupported return kind '{contract.return_kind}'.",
                    obj=action,
                    id="backend_platform.E028",
                )
            )
        if contract.action_kind == "collection" and contract.return_kind not in {
            "collection",
            "status_collection",
        }:
            errors.append(
                Error(
                    f"Collection controller action '{contract.action_name}' must return a collection-compatible shape.",
                    obj=action,
                    id="backend_platform.E029",
                )
            )
        for dependency in contract.dependency_params:
            try:
                dependency_type = import_string(dependency.type_name)
                declaration = describe_injectable(dependency_type)
                weak_parameters = tuple(
                    parameter.name
                    for parameter in declaration.parameters
                    if parameter.annotation_kind
                    in {
                        InjectableAnnotationKind.ANY,
                        InjectableAnnotationKind.FORWARD_REF,
                        InjectableAnnotationKind.UNKNOWN,
                    }
                    and not parameter.has_default
                )
                if weak_parameters:
                    errors.append(
                        Error(
                            f"Controller action '{contract.action_name}' depends on weakly declared injectable '{dependency.type_name}'.",
                            hint="Injectable constructor parameters reachable from controller actions must use concrete type annotations. Weak parameters: "
                            + ", ".join(sorted(weak_parameters))
                            + ".",
                            obj=action,
                            id="backend_platform.E053",
                        )
                    )
                    continue
                dependency_registry.validate_resolvable(dependency_type)
            except Exception as exc:
                errors.append(
                    Error(
                        f"Controller action '{contract.action_name}' declares unresolved dependency '{dependency.name}'.",
                        hint=str(exc),
                        obj=action,
                        id="backend_platform.E031",
                    )
                )
        request_type = getattr(invocation_plan, "request_type", None)
        access_action_spec = getattr(invocation_plan, "access_action_spec", None)
        if (
            isinstance(request_type, type)
            and issubclass(request_type, RequestContract)
            and request_type.declared_operation_kind() == RequestOperationKind.MUTATION
            and access_action_spec is None
        ):
            errors.append(
                Error(
                    f"Mutation controller action '{contract.action_name}' must declare an access_action on its request type.",
                    hint="Use a mutation request kit that declares operation_kind, and bind an AccessPolicyAction on the request type.",
                    obj=action,
                    id="backend_platform.E042",
                )
            )
        if (
            isinstance(request_type, type)
            and issubclass(request_type, RequestContract)
            and request_type.declared_operation_kind() == RequestOperationKind.QUERY
            and is_governed_query_request_type(request_type)
            and request_type.declared_access_action() is None
            and request_type.declared_access_visibility() is None
        ):
            errors.append(
                Error(
                    f"Governed query controller action '{contract.action_name}' must declare an access_action or access_visibility on its request type.",
                    hint="Use a governed query request kit that declares operation_kind and bind exactly one AccessPolicyAction or AccessPolicyVisibility on the request type.",
                    obj=action,
                    id="backend_platform.E050",
                )
            )
    return errors


@register(Tags.compatibility)
def check_injectable_declarations(
    app_configs: Sequence[Any] | None = None,
    **kwargs: object,
) -> list[Error]:
    errors: list[Error] = []
    injectables, import_failures = collect_declared_injectables(app_configs)
    for module_name, exc in import_failures:
        if is_test_only_import_failure(module_name, exc):
            continue
        errors.append(
            Error(
                f"Injectable module '{module_name}' could not be imported during startup checks.",
                hint=str(exc),
                obj=module_name,
                id="backend_platform.E043",
            )
        )
    for dependency_type in injectables:
        try:
            declaration = describe_injectable(dependency_type)
            for parameter in declaration.parameters:
                if (
                    parameter.annotation_kind == InjectableAnnotationKind.MISSING
                    and not parameter.has_default
                ):
                    raise PlatformConfigurationError(
                        f"Dependency '{dependency_type.__name__}' declares untyped constructor parameter '{parameter.name}'.",
                        code="dependency_constructor_annotation_missing",
                        detail={
                            "dependency_type": dependency_type.__name__,
                            "parameter": parameter.name,
                        },
                    )
                if (
                    parameter.annotation_kind
                    in {
                        InjectableAnnotationKind.ANY,
                        InjectableAnnotationKind.FORWARD_REF,
                        InjectableAnnotationKind.UNKNOWN,
                    }
                    and not parameter.has_default
                ):
                    raise PlatformConfigurationError(
                        f"Dependency '{dependency_type.__name__}' declares weak constructor annotation for '{parameter.name}'.",
                        code="dependency_constructor_annotation_weak",
                        detail={
                            "dependency_type": dependency_type.__name__,
                            "parameter": parameter.name,
                            "annotation_kind": parameter.annotation_kind.value,
                        },
                    )
            dependency_registry.validate_resolvable(dependency_type)
        except Exception as exc:
            error_id = "backend_platform.E044"
            if (
                isinstance(exc, PlatformConfigurationError)
                and exc.code == "dependency_constructor_annotation_weak"
            ):
                error_id = "backend_platform.E052"
            errors.append(
                Error(
                    f"Injectable '{dependency_type.__module__}.{dependency_type.__name__}' is not structurally resolvable.",
                    hint=str(exc),
                    obj=dependency_type,
                    id=error_id,
                )
            )
    return errors
