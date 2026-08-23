from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any, cast, get_type_hints

from backend_platform.api.dependency_contracts import (
    DependencyLifecycle,
    DependencyRegistration,
    InjectableAnnotationKind,
    InjectableDeclarationContract,
    InjectableParameterContract,
    describe_annotation,
)
from backend_platform.api.errors import PlatformConfigurationError, PlatformDeclarationError


class _DependencyProviderRegistration:
    def __init__(
        self,
        *,
        dependency_type: type[Any],
        provider: Callable[[], object],
        lifecycle: DependencyLifecycle,
        source: str,
    ) -> None:
        self.dependency_type = dependency_type
        self.provider = provider
        self.lifecycle = lifecycle
        self.source = source
        self._singleton_instance: object | None = None
        self._singleton_initialized = False

    def resolve(self) -> object:
        if self.lifecycle == DependencyLifecycle.SINGLETON:
            if not self._singleton_initialized:
                self._singleton_instance = self.provider()
                self._singleton_initialized = True
            return self._singleton_instance
        return self.provider()


def injectable(
    target: type[Any] | None = None,
    *,
    lifecycle: DependencyLifecycle = DependencyLifecycle.TRANSIENT,
) -> type[Any] | Callable[[type[Any]], type[Any]]:
    def decorator(dependency_type: type[Any]) -> type[Any]:
        dependency_type.__dependency_injectable__ = True
        dependency_type.__dependency_lifecycle__ = lifecycle
        return dependency_type

    if target is None:
        return decorator
    return decorator(target)


class DependencyRegistry:
    def __init__(self) -> None:
        self._providers: dict[type[Any], _DependencyProviderRegistration] = {}
        self._autowired_singletons: dict[type[Any], object] = {}

    def clear(self) -> None:
        self._providers.clear()
        self._autowired_singletons.clear()

    def contains(self, dependency_type: type[Any]) -> bool:
        return dependency_type in self._providers

    def register(
        self,
        dependency_type: type[Any],
        provider: Callable[[], object],
        *,
        lifecycle: DependencyLifecycle = DependencyLifecycle.TRANSIENT,
        source: str | None = None,
    ) -> None:
        if dependency_type in self._providers:
            raise PlatformDeclarationError(
                f"Dependency provider already registered for '{dependency_type.__name__}'.",
                code="duplicate_dependency_provider",
                detail={"dependency_type": dependency_type.__name__},
            )
        self._providers[dependency_type] = _DependencyProviderRegistration(
            dependency_type=dependency_type,
            provider=provider,
            lifecycle=lifecycle,
            source=source or "provider",
        )

    def resolve(self, dependency_type: type[Any]) -> object:
        return self._resolve(dependency_type, stack=())

    def validate_resolvable(self, dependency_type: type[Any]) -> None:
        self._validate_resolvable(dependency_type, stack=())

    def describe(self, dependency_type: type[Any]) -> DependencyRegistration | None:
        registration = self._providers.get(dependency_type)
        if registration is None:
            return None
        return DependencyRegistration(
            type_name=f"{dependency_type.__module__}.{dependency_type.__name__}",
            lifecycle=registration.lifecycle,
            source=registration.source,
        )

    def describe_injectable(self, dependency_type: type[Any]) -> InjectableDeclarationContract:
        signature = inspect.signature(dependency_type)
        try:
            type_hints = get_type_hints(dependency_type.__init__, include_extras=True)
        except Exception:
            type_hints = {}
        parameters: list[InjectableParameterContract] = []
        for parameter in signature.parameters.values():
            if parameter.name == "self":
                continue
            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            annotation_kind, annotation_name = describe_annotation(
                raw_annotation=parameter.annotation,
                resolved_annotation=type_hints.get(parameter.name),
            )
            parameters.append(
                InjectableParameterContract(
                    name=parameter.name,
                    annotation_kind=annotation_kind,
                    annotation_name=annotation_name,
                    has_default=parameter.default is not inspect.Signature.empty,
                )
            )
        return InjectableDeclarationContract(
            type_name=f"{dependency_type.__module__}.{dependency_type.__name__}",
            injectable=getattr(dependency_type, "__dependency_injectable__", False) is True,
            lifecycle=cast(
                DependencyLifecycle,
                getattr(
                    dependency_type,
                    "__dependency_lifecycle__",
                    DependencyLifecycle.TRANSIENT,
                ),
            ),
            parameters=tuple(parameters),
        )

    def _resolve(
        self,
        dependency_type: type[Any],
        *,
        stack: tuple[type[Any], ...],
    ) -> object:
        if dependency_type in stack:
            raise PlatformConfigurationError(
                f"Dependency resolution cycle detected for '{dependency_type.__name__}'.",
                code="dependency_resolution_cycle",
                detail={
                    "dependency_type": dependency_type.__name__,
                    "resolution_path": tuple(item.__name__ for item in (*stack, dependency_type)),
                },
            )
        registration = self._providers.get(dependency_type)
        if registration is not None:
            instance = registration.resolve()
            if not isinstance(instance, dependency_type):
                raise PlatformConfigurationError(
                    f"Dependency provider returned invalid instance for '{dependency_type.__name__}'.",
                    code="dependency_provider_invalid_instance",
                    detail={
                        "dependency_type": dependency_type.__name__,
                        "instance_type": type(instance).__name__,
                    },
                )
            return instance
        try:
            self._ensure_autowire_allowed(dependency_type)
            lifecycle = cast(
                DependencyLifecycle,
                getattr(
                    dependency_type,
                    "__dependency_lifecycle__",
                    DependencyLifecycle.TRANSIENT,
                ),
            )
            if (
                lifecycle == DependencyLifecycle.SINGLETON
                and dependency_type in self._autowired_singletons
            ):
                return self._autowired_singletons[dependency_type]
            return self._autowire(dependency_type, stack=(*stack, dependency_type))
        except PlatformConfigurationError:
            raise
        except Exception as exc:
            raise PlatformConfigurationError(
                f"Could not resolve dependency '{dependency_type.__name__}'.",
                code="dependency_resolution_failed",
                detail={
                    "dependency_type": dependency_type.__name__,
                    "reason": str(exc),
                },
            ) from exc

    def _autowire(
        self,
        dependency_type: type[Any],
        *,
        stack: tuple[type[Any], ...],
    ) -> object:
        signature = inspect.signature(dependency_type)
        try:
            type_hints = get_type_hints(dependency_type.__init__, include_extras=True)
        except Exception:
            type_hints = {}
        kwargs: dict[str, object] = {}
        for parameter in signature.parameters.values():
            if parameter.name == "self":
                continue
            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            annotation_kind, annotation_name = describe_annotation(
                raw_annotation=parameter.annotation,
                resolved_annotation=type_hints.get(parameter.name),
            )
            if annotation_kind == InjectableAnnotationKind.MISSING:
                if parameter.default is not inspect.Signature.empty:
                    continue
                raise PlatformConfigurationError(
                    f"Dependency '{dependency_type.__name__}' declares untyped constructor parameter '{parameter.name}'.",
                    code="dependency_constructor_annotation_missing",
                    detail={
                        "dependency_type": dependency_type.__name__,
                        "parameter": parameter.name,
                    },
                )
            if annotation_kind in {
                InjectableAnnotationKind.ANY,
                InjectableAnnotationKind.FORWARD_REF,
                InjectableAnnotationKind.UNKNOWN,
            }:
                if parameter.default is not inspect.Signature.empty:
                    continue
                raise PlatformConfigurationError(
                    f"Dependency '{dependency_type.__name__}' declares weak constructor annotation for '{parameter.name}'.",
                    code="dependency_constructor_annotation_weak",
                    detail={
                        "dependency_type": dependency_type.__name__,
                        "parameter": parameter.name,
                        "annotation_kind": annotation_kind.value,
                        "annotation_name": annotation_name,
                    },
                )
            annotation = type_hints.get(parameter.name)
            kwargs[parameter.name] = self._resolve(annotation, stack=stack)
        instance = dependency_type(**kwargs)
        lifecycle = cast(
            DependencyLifecycle,
            getattr(
                dependency_type,
                "__dependency_lifecycle__",
                DependencyLifecycle.TRANSIENT,
            ),
        )
        if lifecycle == DependencyLifecycle.SINGLETON:
            self._autowired_singletons[dependency_type] = instance
        return instance

    def _ensure_autowire_allowed(self, dependency_type: type[Any]) -> None:
        if getattr(dependency_type, "__dependency_injectable__", False) is True:
            return
        raise PlatformConfigurationError(
            f"Dependency '{dependency_type.__name__}' must be explicitly registered or marked injectable.",
            code="dependency_not_declared_injectable",
            detail={"dependency_type": dependency_type.__name__},
        )

    def _validate_resolvable(
        self,
        dependency_type: type[Any],
        *,
        stack: tuple[type[Any], ...],
    ) -> None:
        if dependency_type in stack:
            raise PlatformConfigurationError(
                f"Dependency resolution cycle detected for '{dependency_type.__name__}'.",
                code="dependency_resolution_cycle",
                detail={
                    "dependency_type": dependency_type.__name__,
                    "resolution_path": tuple(item.__name__ for item in (*stack, dependency_type)),
                },
            )
        registration = self._providers.get(dependency_type)
        if registration is not None:
            return
        self._ensure_autowire_allowed(dependency_type)
        signature = inspect.signature(dependency_type)
        try:
            type_hints = get_type_hints(dependency_type.__init__, include_extras=True)
        except Exception:
            type_hints = {}
        for parameter in signature.parameters.values():
            if parameter.name == "self":
                continue
            if parameter.kind in (
                inspect.Parameter.VAR_POSITIONAL,
                inspect.Parameter.VAR_KEYWORD,
            ):
                continue
            annotation_kind, annotation_name = describe_annotation(
                raw_annotation=parameter.annotation,
                resolved_annotation=type_hints.get(parameter.name),
            )
            if annotation_kind == InjectableAnnotationKind.MISSING:
                if parameter.default is not inspect.Signature.empty:
                    continue
                raise PlatformConfigurationError(
                    f"Dependency '{dependency_type.__name__}' declares untyped constructor parameter '{parameter.name}'.",
                    code="dependency_constructor_annotation_missing",
                    detail={
                        "dependency_type": dependency_type.__name__,
                        "parameter": parameter.name,
                    },
                )
            if annotation_kind in {
                InjectableAnnotationKind.ANY,
                InjectableAnnotationKind.FORWARD_REF,
                InjectableAnnotationKind.UNKNOWN,
            }:
                if parameter.default is not inspect.Signature.empty:
                    continue
                raise PlatformConfigurationError(
                    f"Dependency '{dependency_type.__name__}' declares weak constructor annotation for '{parameter.name}'.",
                    code="dependency_constructor_annotation_weak",
                    detail={
                        "dependency_type": dependency_type.__name__,
                        "parameter": parameter.name,
                        "annotation_kind": annotation_kind.value,
                        "annotation_name": annotation_name,
                    },
                )
            annotation = type_hints.get(parameter.name)
            self._validate_resolvable(annotation, stack=(*stack, dependency_type))


dependency_registry = DependencyRegistry()


def describe_injectable(dependency_type: type[Any]) -> InjectableDeclarationContract:
    return dependency_registry.describe_injectable(dependency_type)


__all__ = [
    "InjectableAnnotationKind",
    "InjectableDeclarationContract",
    "InjectableParameterContract",
    "DependencyLifecycle",
    "DependencyRegistration",
    "DependencyRegistry",
    "describe_injectable",
    "dependency_registry",
    "injectable",
]
