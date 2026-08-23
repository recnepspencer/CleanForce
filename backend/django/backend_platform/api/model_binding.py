from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, ClassVar, Generic, TypeVar

from django.http import HttpRequest

from backend_platform.api.errors import (
    BadRequestError,
    PlatformConfigurationError,
    PlatformDeclarationError,
)
from backend_platform.api.model_registry import (
    BoundT,
    ModelBinder,
    ModelBinderRegistry,
    ModelBindingContract,
    ScopedModelBindingContract,
    model_binder_registry,
)

PathT = TypeVar("PathT")
ValueT = TypeVar("ValueT")


@dataclass(frozen=True, slots=True)
class RouteModelBindingStep:
    binder_key: str
    route_param: str
    output_name: str
    scope_from: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class RouteValueBindingStep(Generic[ValueT]):
    route_param: str
    output_name: str
    parser: Callable[[str], ValueT] | None = None


@dataclass(frozen=True, slots=True)
class RoutePathBinding(Generic[PathT]):
    steps: tuple[RouteModelBindingStep | RouteValueBindingStep[Any], ...]
    builder: Callable[[dict[str, object]], PathT] | None = None
    resolver: Callable[[RoutePathBinding[Any], HttpRequest, Mapping[str, str]], object] | None = (
        None
    )


class BoundPathArtifact:
    __slots__ = ()
    path_binding: ClassVar[RoutePathBinding[Any] | None] = None
    _construction_token = object()

    def __init__(self, token: object) -> None:
        if token is not self._construction_token:
            raise PlatformDeclarationError(
                f"{type(self).__name__} must be constructed through from_bound_values().",
                code="invalid_bound_path_construction",
            )

    @classmethod
    def from_bound_values(cls, **values: object):
        cls.validate_bound_values(**values)
        return cls(cls._construction_token, **values)

    @classmethod
    def validate_bound_values(cls, **values: object) -> None:
        return None


class RouteBoundValues(Mapping[str, object]):
    def __init__(self, values: Mapping[str, object]) -> None:
        self._values = MappingProxyType(dict(values))

    def __getitem__(self, key: str) -> object:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def as_dict(self) -> dict[str, object]:
        return dict(self._values)


def route_model_binding_step(
    *,
    binder_key: str,
    route_param: str,
    output_name: str,
    scope_from: Mapping[str, str] | None = None,
) -> RouteModelBindingStep:
    return RouteModelBindingStep(
        binder_key=binder_key,
        route_param=route_param,
        output_name=output_name,
        scope_from=tuple(
            (scope_key, source_name) for scope_key, source_name in (scope_from or {}).items()
        ),
    )


def route_path_binding(
    *steps: RouteModelBindingStep | RouteValueBindingStep[Any],
    builder: Callable[[dict[str, object]], PathT] | None = None,
) -> RoutePathBinding[PathT]:
    return RoutePathBinding(steps=steps, builder=builder, resolver=resolve_route_path_binding)


def bound_path_builder(path_type: type[PathT]) -> Callable[[dict[str, object]], PathT]:
    build_from_bound_values = getattr(path_type, "from_bound_values", None)
    if not callable(build_from_bound_values):
        raise PlatformDeclarationError(
            f"{path_type.__name__} must expose from_bound_values(**values).",
            code="invalid_bound_path_type",
        )
    return lambda resolved: build_from_bound_values(**resolved)


def route_value_binding_step(
    *,
    route_param: str,
    output_name: str,
    parser: Callable[[str], ValueT] | None = None,
) -> RouteValueBindingStep[ValueT]:
    return RouteValueBindingStep(
        route_param=route_param,
        output_name=output_name,
        parser=parser,
    )


def resolve_route_path_binding(
    binding: RoutePathBinding[PathT],
    request: HttpRequest,
    route_params: Mapping[str, str],
) -> PathT | object:
    resolved: dict[str, object] = {}
    for step in binding.steps:
        raw_value = _required_route_param(route_params, step.route_param, binding_step=step)
        if isinstance(step, RouteValueBindingStep):
            resolved[step.output_name] = _resolve_route_value_step(step, raw_value)
            continue
        context = {}
        binder = model_binder_registry.resolve(step.binder_key)
        if binder.contract.path_param != step.route_param:
            raise PlatformDeclarationError(
                f"Route binding step '{step.output_name}' declares route param '{step.route_param}' "
                f"but binder '{step.binder_key}' expects '{binder.contract.path_param}'.",
                code="route_binding_param_mismatch",
                detail={
                    "output_name": step.output_name,
                    "binder_key": step.binder_key,
                    "declared_route_param": step.route_param,
                    "binder_route_param": binder.contract.path_param,
                },
            )
        for scope_key, source_name in step.scope_from:
            try:
                context[scope_key] = resolved[source_name]
            except KeyError as exc:
                raise PlatformDeclarationError(
                    f"Route binding step '{step.output_name}' references unresolved source '{source_name}'.",
                    code="unresolved_route_binding_source",
                    detail={
                        "output_name": step.output_name,
                        "source_name": source_name,
                        "route_param": step.route_param,
                    },
                ) from exc
        bind_fn = bind_scoped_model if step.scope_from else bind_model
        resolved[step.output_name] = bind_fn(
            step.binder_key,
            request,
            raw_value,
            **context,
        )
    if binding.builder is not None:
        try:
            return binding.builder(dict(resolved))
        except PlatformDeclarationError:
            raise
        except Exception as exc:
            raise PlatformDeclarationError(
                "Route path binding builder failed.",
                code="route_path_builder_failed",
                detail={
                    "resolved_keys": tuple(sorted(resolved.keys())),
                    "error": str(exc),
                },
            ) from exc
    if len(resolved) == 1:
        return next(iter(resolved.values()))
    return RouteBoundValues(resolved)


def _required_route_param(
    route_params: Mapping[str, str],
    route_param: str,
    *,
    binding_step: RouteModelBindingStep | RouteValueBindingStep[Any],
) -> str:
    try:
        return route_params[route_param]
    except KeyError as exc:
        step_name = getattr(binding_step, "binder_key", route_param)
        raise BadRequestError(
            f"Route parameter '{route_param}' is required for binding step '{step_name}'.",
            code="missing_route_param",
            detail={
                "route_param": route_param,
                "binding_step": step_name,
            },
        ) from exc


def _resolve_route_value_step(
    step: RouteValueBindingStep[ValueT],
    raw_value: str,
) -> ValueT | str:
    if step.parser is None:
        return raw_value
    try:
        return step.parser(raw_value)
    except Exception as exc:
        raise BadRequestError(
            f"Route parameter '{step.route_param}' could not be parsed.",
            code="invalid_route_param",
            detail={
                "route_param": step.route_param,
                "raw_value": raw_value,
                "output_name": step.output_name,
            },
        ) from exc


def bind_model(
    key: str,
    request: HttpRequest,
    raw_value: str,
    **context: object,
) -> Any:
    return model_binder_registry.bind(key, request, raw_value, **context)


def bind_scoped_model(
    key: str,
    request: HttpRequest,
    raw_value: str,
    **context: object,
) -> Any:
    return model_binder_registry.bind_scoped(key, request, raw_value, **context)


def resolve_bound_model_parameter(
    path: object,
    *,
    parameter_name: str,
    model_type: type[BoundT],
) -> BoundT:
    named_match: BoundT | None = None
    matches: list[BoundT] = []
    for candidate_name, candidate in _iter_bound_path_candidates(path):
        if not isinstance(candidate, model_type):
            continue
        if candidate_name == parameter_name:
            named_match = candidate
            break
        matches.append(candidate)
    if named_match is not None:
        return named_match
    if isinstance(path, model_type):
        return path
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise PlatformDeclarationError(
            f"Bound path contains multiple '{model_type.__name__}' values for controller parameter '{parameter_name}'.",
            code="ambiguous_controller_model_parameter",
            detail={
                "parameter": parameter_name,
                "model_type": model_type.__name__,
            },
        )
    raise PlatformConfigurationError(
        f"Bound path does not provide '{model_type.__name__}' for controller parameter '{parameter_name}'.",
        code="missing_controller_model_parameter",
        detail={
            "parameter": parameter_name,
            "model_type": model_type.__name__,
            "path_type": type(path).__name__,
        },
    )


def _iter_bound_path_candidates(path: object) -> Iterator[tuple[str, object]]:
    if isinstance(path, RouteBoundValues):
        yield from path.items()
        return
    if isinstance(path, BoundPathArtifact):
        for attribute_name in _bound_path_attribute_names(type(path)):
            yield attribute_name, getattr(path, attribute_name)
        return


def _bound_path_attribute_names(path_type: type[BoundPathArtifact]) -> tuple[str, ...]:
    discovered: list[str] = []
    for candidate_type in path_type.__mro__:
        slots = getattr(candidate_type, "__slots__", ())
        if isinstance(slots, str):
            slots = (slots,)
        for slot in slots:
            if slot.startswith("_") or slot == "__weakref__":
                continue
            if slot not in discovered:
                discovered.append(slot)
    return tuple(discovered)


__all__ = [
    "ModelBinder",
    "ModelBinderRegistry",
    "ModelBindingContract",
    "PathT",
    "BoundPathArtifact",
    "RouteModelBindingStep",
    "RouteBoundValues",
    "RoutePathBinding",
    "RouteValueBindingStep",
    "ScopedModelBindingContract",
    "bind_model",
    "bind_scoped_model",
    "model_binder_registry",
    "resolve_bound_model_parameter",
    "bound_path_builder",
    "resolve_route_path_binding",
    "route_model_binding_step",
    "route_path_binding",
    "route_value_binding_step",
]
