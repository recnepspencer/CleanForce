"""Serializable controller invocation contracts."""

from backend_platform.contracts import StrictContract


class ControllerDependencyParameterContract(StrictContract):
    name: str
    type_name: str


class ControllerModelParameterContract(StrictContract):
    name: str
    type_name: str
    binder_key: str


class ControllerInvocationPlanContract(StrictContract):
    action_name: str
    request_type_name: str
    request_param: str
    model_params: tuple[ControllerModelParameterContract, ...] = ()
    dependency_params: tuple[ControllerDependencyParameterContract, ...] = ()
    access_decision_param: str | None = None
    access_decision_kind: str | None = None
    payload_arg: str | None = None
    payload_type_name: str | None = None
    action_kind: str
    return_kind: str
    return_resource_type_name: str | None = None
    return_type_name: str | None = None


__all__ = [
    "ControllerDependencyParameterContract",
    "ControllerInvocationPlanContract",
    "ControllerModelParameterContract",
]
