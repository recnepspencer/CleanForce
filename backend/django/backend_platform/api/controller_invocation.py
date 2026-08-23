"""Controller invocation planning and execution."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, Generic, TypeVar, cast

from backend_platform.api.controller_analysis import (
    annotation_type_name,
    is_request_annotation,
    resolve_action_type_hints,
    resolve_return_contract,
    type_name,
)
from backend_platform.api.controller_contracts import (
    ControllerDependencyParameterContract,
    ControllerInvocationPlanContract,
    ControllerModelParameterContract,
)
from backend_platform.api.dependencies import dependency_registry
from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.model_binding import (
    RoutePathBinding,
    model_binder_registry,
    resolve_bound_model_parameter,
)
from backend_platform.api.response_artifacts import (
    FileResponseArtifact,
    NoContentResponseArtifact,
    OptionalResourceResponseArtifact,
    ResourceResponseArtifact,
)
from backend_platform.api.transport import (
    render_collection_response,
    render_file_response,
    render_no_content_response,
    render_operation_resource,
    render_optional_resource_response,
    render_resource_response,
    render_status_resource_response,
)
from backend_platform.authorization.policy.decisions import AccessActionDecision, VisibilityDecision
from backend_platform.operations.contracts import OperationResult
from backend_platform.requests import RequestContract
from backend_platform.resources import ResourceContract

RequestT = TypeVar("RequestT", bound=RequestContract)


class ControllerInvocationPlan(Generic[RequestT]):
    def __init__(
        self,
        *,
        action: Callable[..., Any],
        request_type: type[RequestT],
        payload_type: type[object] | None,
        payload_arg: str,
        action_kind: str,
    ) -> None:
        self.action = action
        self.request_type = request_type
        self.payload_type = payload_type
        self.payload_arg = payload_arg
        self.action_kind = action_kind
        self.access_action_spec = request_type.declared_access_action()
        self.access_visibility_spec = request_type.declared_access_visibility()
        self.signature = inspect.signature(action)
        self.type_hints = resolve_action_type_hints(
            action,
            request_type=request_type,
            payload_type=payload_type,
        )
        self.parameters = tuple(self.signature.parameters.values())
        self.request_param = self._resolve_request_param()
        self.return_kind, self.return_resource_type = resolve_return_contract(
            self.type_hints.get("return"),
        )
        self.access_decision_param, self.access_decision_kind = (
            self._resolve_access_decision_param()
        )
        self.model_params = tuple(
            parameter
            for parameter in self.parameters
            if parameter.name != self.request_param
            and parameter.name != self.access_decision_param
            and self._is_model_parameter(parameter)
        )
        if self.model_params and (
            not request_type.requires_path
            or not isinstance(request_type.declared_path_binding(), RoutePathBinding)
        ):
            raise PlatformDeclarationError(
                "Controller actions that declare bound model parameters require a declared route path binding.",
                code="controller_action_model_params_require_path",
                detail={
                    "action": action.__qualname__,
                    "request_type": request_type.__name__,
                },
            )
        self._validate_dependency_params()
        self.dependency_params = tuple(
            parameter
            for parameter in self.parameters
            if parameter.name != self.request_param
            and parameter.name != self.access_decision_param
            and parameter not in self.model_params
        )
        if self.return_kind == "optional_resource_invalid":
            raise PlatformDeclarationError(
                "Controller actions must use OptionalResourceResponseArtifact[...] for optional resource responses.",
                code="controller_action_optional_resource_return_not_supported",
                detail={
                    "action": action.__qualname__,
                    "return_type": annotation_type_name(self.type_hints.get("return")),
                },
            )
        if self.return_kind == "invalid":
            raise PlatformDeclarationError(
                "Controller actions must declare a supported return annotation.",
                code="controller_action_invalid_return_annotation",
                detail={
                    "action": action.__qualname__,
                    "return_type": annotation_type_name(self.type_hints.get("return")),
                },
            )
        self.contract = ControllerInvocationPlanContract(
            action_name=f"{action.__module__}.{action.__qualname__}",
            request_type_name=f"{request_type.__module__}.{request_type.__name__}",
            request_param=self.request_param,
            model_params=tuple(
                ControllerModelParameterContract(
                    name=parameter.name,
                    type_name=type_name(cast(type[Any], self.type_hints[parameter.name])),
                    binder_key=model_binder_registry.resolve_key_for_type(
                        cast(type[Any], self.type_hints[parameter.name]),
                    ),
                )
                for parameter in self.model_params
            ),
            dependency_params=tuple(
                ControllerDependencyParameterContract(
                    name=parameter.name,
                    type_name=type_name(cast(type[Any], self.type_hints[parameter.name])),
                )
                for parameter in self.dependency_params
            ),
            access_decision_param=self.access_decision_param,
            access_decision_kind=self.access_decision_kind,
            payload_arg=payload_arg if payload_type is not None else None,
            payload_type_name=(None if payload_type is None else type_name(payload_type)),
            action_kind=action_kind,
            return_kind=self.return_kind,
            return_resource_type_name=(
                None if self.return_resource_type is None else type_name(self.return_resource_type)
            ),
            return_type_name=annotation_type_name(self.type_hints.get("return")),
        )

    def invoke(self, request: RequestT) -> Any:
        resolved_models = {
            parameter.name: resolve_bound_model_parameter(
                request.require_path(),
                parameter_name=parameter.name,
                model_type=cast(type[Any], self.type_hints[parameter.name]),
            )
            for parameter in self.model_params
        }
        resolved_access_decision = self._resolve_access_decision(
            request,
            resolved_models=resolved_models,
        )
        args: list[object] = []
        for parameter in self.parameters:
            if parameter.name == self.request_param:
                args.append(request)
                continue
            if parameter.name == self.access_decision_param:
                args.append(resolved_access_decision)
                continue
            if parameter in self.model_params:
                args.append(resolved_models[parameter.name])
                continue
            annotation = cast(type[Any], self.type_hints[parameter.name])
            args.append(dependency_registry.resolve(annotation))
        return self.render_result(self.action(*args))

    def render_result(self, result: Any) -> Any:
        if isinstance(result, ResourceResponseArtifact):
            if result.is_collection:
                return render_collection_response(
                    cast(ResourceResponseArtifact[tuple[Any, ...]], result)
                )
            if result.status_code == 200:
                return render_resource_response(result)
            return render_status_resource_response(result)
        if isinstance(result, NoContentResponseArtifact):
            return render_no_content_response(result)
        if isinstance(result, FileResponseArtifact):
            return render_file_response(result)
        if isinstance(result, OptionalResourceResponseArtifact):
            return render_optional_resource_response(result)
        if isinstance(result, OperationResult):
            resource_type = self.return_resource_type
            if resource_type is None and isinstance(result.payload, ResourceContract):
                resource_type = type(result.payload)
            return render_operation_resource(result, resource_type=resource_type)
        return result

    def _resolve_request_param(self) -> str:
        if not self.parameters:
            raise PlatformDeclarationError(
                "Controller actions must declare a request parameter.",
                code="controller_action_missing_request_parameter",
                detail={"action": self.action.__qualname__},
            )

        resolved_request_param_name: str | None = None
        for parameter in self.parameters:
            annotation = self.type_hints.get(parameter.name)
            if is_request_annotation(annotation, self.request_type):
                if resolved_request_param_name is not None:
                    raise PlatformDeclarationError(
                        "Controller actions may declare only one request parameter.",
                        code="controller_action_duplicate_request_parameter",
                        detail={"action": self.action.__qualname__},
                    )
                resolved_request_param_name = parameter.name
                continue
            if not isinstance(annotation, type):
                raise PlatformDeclarationError(
                    "Controller action parameters must use concrete type annotations.",
                    code="controller_action_invalid_parameter_annotation",
                    detail={
                        "action": self.action.__qualname__,
                        "parameter": parameter.name,
                    },
                )

        if resolved_request_param_name is None:
            raise PlatformDeclarationError(
                "Controller actions must declare the request type explicitly.",
                code="controller_action_request_type_missing",
                detail={
                    "action": self.action.__qualname__,
                    "request_type": self.request_type.__name__,
                },
            )
        return resolved_request_param_name

    def _resolve_access_decision_param(self) -> tuple[str | None, str | None]:
        resolved_name: str | None = None
        resolved_kind: str | None = None
        for parameter in self.parameters:
            if parameter.name == self.request_param:
                continue
            annotation = self.type_hints.get(parameter.name)
            if annotation is AccessActionDecision:
                self._assert_declared_access_spec(
                    kind="action",
                    parameter_name=parameter.name,
                )
                if resolved_name is not None:
                    raise PlatformDeclarationError(
                        "Controller actions may declare only one access decision parameter.",
                        code="controller_action_duplicate_access_decision_parameter",
                        detail={"action": self.action.__qualname__},
                    )
                resolved_name = parameter.name
                resolved_kind = "action"
                continue
            if annotation is VisibilityDecision:
                self._assert_declared_access_spec(
                    kind="visibility",
                    parameter_name=parameter.name,
                )
                if resolved_name is not None:
                    raise PlatformDeclarationError(
                        "Controller actions may declare only one access decision parameter.",
                        code="controller_action_duplicate_access_decision_parameter",
                        detail={"action": self.action.__qualname__},
                    )
                resolved_name = parameter.name
                resolved_kind = "visibility"
        return resolved_name, resolved_kind

    def _assert_declared_access_spec(self, *, kind: str, parameter_name: str) -> None:
        declared = self.access_action_spec if kind == "action" else self.access_visibility_spec
        if declared is None:
            raise PlatformDeclarationError(
                "Controller access decision parameters require a declared request access policy.",
                code="controller_action_missing_access_policy",
                detail={
                    "action": self.action.__qualname__,
                    "parameter": parameter_name,
                    "kind": kind,
                    "request_type": self.request_type.__name__,
                },
            )

    def _resolve_access_decision(
        self,
        request: RequestT,
        *,
        resolved_models: dict[str, object],
    ) -> AccessActionDecision | VisibilityDecision | None:
        if self.access_decision_kind is None:
            return None
        if self.access_decision_kind == "action":
            return request.resolve_access_action_decision(
                policy_spec=cast(Any, self.access_action_spec),
                resolved_models=resolved_models,
            )
        return request.resolve_visibility_decision(
            policy_spec=cast(Any, self.access_visibility_spec),
            resolved_models=resolved_models,
        )

    def _is_model_parameter(self, parameter: inspect.Parameter) -> bool:
        annotation = self.type_hints.get(parameter.name)
        return isinstance(annotation, type) and model_binder_registry.contains_bound_type(
            annotation
        )

    def _validate_dependency_params(self) -> None:
        for parameter in self.parameters:
            if parameter.name == self.request_param:
                continue
            if parameter.name == self.access_decision_param:
                continue
            if parameter in self.model_params:
                continue
            annotation = cast(type[Any], self.type_hints[parameter.name])
            dependency_registry.validate_resolvable(annotation)


__all__ = ["ControllerInvocationPlan"]
