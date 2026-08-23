"""Declaration inspection for typed request contracts."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, cast, get_args, get_origin

from django.http import HttpRequest

from backend_platform.requests.access_lowering import classify_declared_access_resource
from backend_platform.requests.errors import RequestBindingError
from backend_platform.requests.request_types import RequestOperationKind

if TYPE_CHECKING:
    from backend_platform.requests.contracts import RequestContract


class RequestDeclarationMixin:
    @classmethod
    def validate_declaration(cls) -> tuple[dict[str, object], ...]:
        if cls.__dict__.get("is_framework_request_base", False):
            return ()
        errors: list[dict[str, object]] = []
        if "operation_kind" in cls.__dict__ and cls.declared_operation_kind() is None:
            errors.append(
                {
                    "loc": ("operation_kind",),
                    "msg": "Request operation_kind declarations must use a RequestOperationKind value.",
                    "type": "invalid",
                }
            )
        if cls.requires_query and cls.declared_query_type() is None:
            errors.append(
                {
                    "loc": ("query",),
                    "msg": "Query request declarations must define a query contract.",
                    "type": "missing",
                }
            )
        query_type = cls.declared_query_type()
        query_contract_declared = "query_contract" in cls.__dict__ or "Query" in cls.__dict__
        if (
            query_contract_declared
            and query_type is not None
            and not isinstance(getattr(query_type, "model_fields", None), dict)
        ):
            errors.append(
                {
                    "loc": ("query",),
                    "msg": "Query request declarations must use a pydantic-compatible query contract.",
                    "type": "invalid",
                }
            )
        if cls.requires_payload and cls.declared_payload_type() is None:
            errors.append(
                {
                    "loc": ("payload",),
                    "msg": "Payload request declarations must define a payload contract.",
                    "type": "missing",
                }
            )
        payload_type = cls.declared_payload_type()
        payload_contract_declared = "payload_contract" in cls.__dict__ or "Payload" in cls.__dict__
        if (
            payload_contract_declared
            and payload_type is not None
            and not isinstance(getattr(payload_type, "model_fields", None), dict)
        ):
            errors.append(
                {
                    "loc": ("payload",),
                    "msg": "Payload request declarations must use a pydantic-compatible payload contract.",
                    "type": "invalid",
                }
            )
        misplaced_payload_declaration = cls.__dict__.get("payload")
        if isinstance(misplaced_payload_declaration, type):
            errors.append(
                {
                    "loc": ("payload",),
                    "msg": "Request payload declarations must use payload_contract or a nested Payload class.",
                    "type": "invalid",
                    "code": "backend_platform.E054",
                }
            )
        if "access_action" in cls.__dict__ and cls.declared_access_action() is None:
            errors.append(
                {
                    "loc": ("access_action",),
                    "msg": "Request access_action declarations must use an AccessPolicyAction.",
                    "type": "invalid",
                }
            )
        if "access_visibility" in cls.__dict__ and cls.declared_access_visibility() is None:
            errors.append(
                {
                    "loc": ("access_visibility",),
                    "msg": "Request access_visibility declarations must use an AccessPolicyVisibility.",
                    "type": "invalid",
                }
            )
        operation_kind = cls.declared_operation_kind()
        access_action = cls.declared_access_action()
        access_visibility = cls.declared_access_visibility()
        if (
            operation_kind is RequestOperationKind.QUERY
            and access_action is not None
            and access_visibility is not None
        ):
            errors.append(
                {
                    "loc": ("access_visibility",),
                    "msg": "Governed query requests must declare exactly one of access_action or access_visibility.",
                    "type": "invalid",
                    "code": "backend_platform.E047",
                }
            )
        if operation_kind is RequestOperationKind.MUTATION and access_visibility is not None:
            errors.append(
                {
                    "loc": ("access_visibility",),
                    "msg": "Mutation requests must declare access_action instead of access_visibility.",
                    "type": "invalid",
                    "code": "backend_platform.E048",
                }
            )
        governed_policy_spec = cls.declared_access_policy_spec()
        if (
            governed_policy_spec is not None
            and cls.governed_request_requires_explicit_or_lowered_resource()
            and not cls.has_custom_build_access_resource()
            and not cls.has_custom_build_access_facts()
        ):
            lowering = classify_declared_access_resource(
                request_type=cast(
                    type["RequestContract[object, object, object, object, object]"],
                    cls,
                ),
                policy_spec=governed_policy_spec,
            )
            if not lowering.lowered:
                errors.append(
                    {
                        "loc": ("access_action",),
                        "msg": (
                            "Governed requests in covered domains must be auto-lowerable or explicitly override "
                            f"build_access_resource(). {lowering.reason}"
                        ),
                        "type": "invalid",
                        "code": "backend_platform.E055",
                    }
                )
        return tuple(errors)

    @classmethod
    def declared_identity_resolver(cls) -> Callable[[HttpRequest], object] | None:
        inherited = getattr(cls, "identity_resolver", None)
        return inherited if callable(inherited) else None

    @classmethod
    def declared_payload_arg(cls) -> str:
        declared = getattr(cls, "payload_arg", "data")
        if not isinstance(declared, str) or not declared:
            raise RequestBindingError("Request payload_arg must be a non-empty string.")
        return declared

    @classmethod
    def declared_operation_kind(cls) -> RequestOperationKind | None:
        declared = getattr(cls, "operation_kind", None)
        return declared if isinstance(declared, RequestOperationKind) else None

    @classmethod
    def declared_access_action(cls) -> object | None:
        from backend_platform.authorization.policy.policies.contracts import AccessPolicyAction

        declared = getattr(cls, "access_action", None)
        return declared if isinstance(declared, AccessPolicyAction) else None

    @classmethod
    def declared_access_visibility(cls) -> object | None:
        from backend_platform.authorization.policy.policies.contracts import AccessPolicyVisibility

        declared = getattr(cls, "access_visibility", None)
        return declared if isinstance(declared, AccessPolicyVisibility) else None

    @classmethod
    def declared_payload_type(cls) -> type[object] | None:
        declared = cls.__dict__.get("payload_contract")
        if isinstance(declared, type):
            return declared
        nested = cls.__dict__.get("Payload")
        if isinstance(nested, type):
            return nested
        inherited = getattr(cls, "payload_contract", None)
        if isinstance(inherited, type):
            return inherited
        generic_payload = _resolve_generic_request_argument(cls, index=3)
        if isinstance(generic_payload, type):
            return generic_payload
        return None

    @classmethod
    def declared_access_policy_spec(cls) -> object | None:
        action = cls.declared_access_action()
        if action is not None:
            return action
        return cls.declared_access_visibility()

    @classmethod
    def has_custom_build_access_resource(cls) -> bool:
        return cls.build_access_resource is not _request_contract_type().build_access_resource

    @classmethod
    def has_custom_build_access_facts(cls) -> bool:
        return cls.build_access_facts is not _request_contract_type().build_access_facts

    @classmethod
    def governed_request_requires_explicit_or_lowered_resource(cls) -> bool:
        policy_spec = cls.declared_access_policy_spec()
        return policy_spec is not None

    @classmethod
    def declared_query_type(cls) -> type[object] | None:
        declared = cls.__dict__.get("query_contract")
        if isinstance(declared, type):
            return declared
        nested = cls.__dict__.get("Query")
        if isinstance(nested, type):
            return nested
        inherited = getattr(cls, "query_contract", None)
        if isinstance(inherited, type):
            return inherited
        generic_query = _resolve_generic_request_argument(cls, index=2)
        if isinstance(generic_query, type):
            return generic_query
        return None

    @classmethod
    def declared_path_artifact_type(cls) -> type[object] | None:
        declared = cls.__dict__.get("path_artifact")
        if isinstance(declared, type):
            return declared
        inherited = getattr(cls, "path_artifact", None)
        if isinstance(inherited, type):
            return inherited
        generic_path = _resolve_generic_request_argument(cls, index=1)
        if isinstance(generic_path, type):
            return generic_path
        return None

    @classmethod
    def declared_path_binding(cls) -> object | None:
        declared = cls.__dict__.get("path_binding")
        if _is_route_path_binding(declared):
            return declared
        if declared is not None:
            return declared
        inherited = getattr(cls, "path_binding", None)
        if _is_route_path_binding(inherited):
            return inherited
        if inherited is not None:
            return inherited
        path_artifact = cls.declared_path_artifact_type()
        if (
            isinstance(path_artifact, type)
            and _is_bound_path_artifact(path_artifact)
            and _is_route_path_binding(path_artifact.path_binding)
        ):
            return path_artifact.path_binding
        return None


def _request_contract_type() -> type[Any]:
    from backend_platform.requests.contracts import RequestContract

    return RequestContract


def _resolve_generic_request_argument(request_type: type[object], *, index: int) -> object | None:
    for base in getattr(request_type, "__orig_bases__", ()):
        origin = get_origin(base)
        if origin is None:
            continue
        if origin is _request_contract_type():
            args = get_args(base)
            if len(args) > index:
                return args[index]
        nested = _resolve_generic_request_argument(origin, index=index)
        if nested is not None:
            return nested
    return None


def _is_route_path_binding(value: object) -> bool:
    return hasattr(value, "steps") and hasattr(value, "builder")


def _is_bound_path_artifact(path_type: type[object]) -> bool:
    return hasattr(path_type, "path_binding") and callable(
        getattr(path_type, "from_bound_values", None)
    )


__all__ = ["RequestDeclarationMixin"]
