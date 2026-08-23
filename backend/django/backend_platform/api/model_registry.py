from __future__ import annotations

from typing import Any, Protocol, TypeVar

from django.http import HttpRequest

from backend_platform.api.errors import (
    BadRequestError,
    NotFoundError,
    PlatformConfigurationError,
    PlatformRegistrationError,
)
from backend_platform.contracts import StrictContract

BoundT = TypeVar("BoundT")


class ModelBindingContract(StrictContract):
    key: str
    path_param: str
    not_found_message: str
    supports_parameter_injection: bool = True


class ScopedModelBindingContract(ModelBindingContract):
    scope_keys: tuple[str, ...] = ()


class ModelBinder(Protocol[BoundT]):
    contract: ModelBindingContract
    bound_type: type[BoundT]

    def bind(self, request: HttpRequest, raw_value: str, **context: object) -> BoundT | None: ...


class ModelBinderRegistry:
    def __init__(self) -> None:
        self._binders: dict[str, ModelBinder[Any]] = {}
        self._binder_keys_by_type: dict[type[Any], tuple[str, ...]] = {}
        self._parameter_binder_key_by_type: dict[type[Any], str] = {}

    def contains(self, key: str) -> bool:
        return key in self._binders

    def register(self, binder: ModelBinder[Any]) -> None:
        key = binder.contract.key
        if key in self._binders:
            raise PlatformRegistrationError(
                f"Model binder already registered for key '{key}'.",
                code="duplicate_model_binder_key",
                detail={"binder_key": key},
            )
        self._binders[key] = binder
        bound_type = getattr(binder, "bound_type", None)
        if isinstance(bound_type, type):
            existing_keys = self._binder_keys_by_type.get(bound_type, ())
            self._binder_keys_by_type[bound_type] = (*existing_keys, key)
            if binder.contract.supports_parameter_injection:
                existing_parameter_key = self._parameter_binder_key_by_type.get(bound_type)
                if existing_parameter_key is not None and existing_parameter_key != key:
                    raise PlatformRegistrationError(
                        f"Model binder already registered for parameter injection type '{bound_type.__name__}'.",
                        code="duplicate_model_binder_parameter_type",
                        detail={
                            "binder_key": key,
                            "existing_binder_key": existing_parameter_key,
                            "bound_type": bound_type.__name__,
                        },
                    )
                self._parameter_binder_key_by_type[bound_type] = key

    def resolve(self, key: str) -> ModelBinder[Any]:
        try:
            return self._binders[key]
        except KeyError as exc:
            raise PlatformConfigurationError(
                f"No model binder registered for key '{key}'.",
                code="missing_model_binder",
            ) from exc

    def bind(
        self,
        key: str,
        request: HttpRequest,
        raw_value: str,
        **context: object,
    ) -> Any:
        binder = self.resolve(key)
        bound = binder.bind(request, raw_value, **context)
        if bound is None:
            raise NotFoundError(
                binder.contract.not_found_message,
                detail={
                    "binder_key": key,
                    "route_param": binder.contract.path_param,
                    "raw_value": raw_value,
                    "scope_keys": tuple(sorted(context.keys())),
                },
            )
        return bound

    def bind_scoped(
        self,
        key: str,
        request: HttpRequest,
        raw_value: str,
        **context: object,
    ) -> Any:
        binder = self.resolve(key)
        contract = binder.contract
        if not isinstance(contract, ScopedModelBindingContract):
            raise BadRequestError(
                f"Model binder '{key}' does not declare scoped binding.",
                code="invalid_model_binding_scope",
                detail={"binder_key": key},
            )
        missing_scope_keys = tuple(
            scope_key
            for scope_key in contract.scope_keys
            if scope_key not in context or context[scope_key] is None
        )
        if missing_scope_keys:
            raise BadRequestError(
                f"Scoped model binding for '{key}' requires context keys: {', '.join(missing_scope_keys)}",
                code="invalid_model_binding_scope",
                detail={
                    "binder_key": key,
                    "missing_scope_keys": missing_scope_keys,
                },
            )
        return self.bind(key, request, raw_value, **context)

    def contains_bound_type(self, bound_type: type[Any]) -> bool:
        return bound_type in self._parameter_binder_key_by_type

    def resolve_key_for_type(self, bound_type: type[Any]) -> str:
        try:
            return self._parameter_binder_key_by_type[bound_type]
        except KeyError as exc:
            raise PlatformConfigurationError(
                f"No model binder registered for type '{bound_type.__name__}'.",
                code="missing_model_binder_type",
                detail={"bound_type": bound_type.__name__},
            ) from exc

    def clear(self) -> None:
        self._binders.clear()
        self._binder_keys_by_type.clear()
        self._parameter_binder_key_by_type.clear()


model_binder_registry = ModelBinderRegistry()
