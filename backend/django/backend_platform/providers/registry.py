from __future__ import annotations

from backend_platform.api.errors import PlatformRegistrationError
from backend_platform.contracts import StrictContract
from backend_platform.providers.contracts import PlatformProvider


class PlatformProviderState(StrictContract):
    key: str
    order: int
    dependencies: tuple[str, ...]
    started: bool
    registered: bool
    booted: bool


class PlatformProviderRegistry:
    def __init__(self) -> None:
        self._providers: dict[str, PlatformProvider] = {}
        self._registered: set[str] = set()
        self._booted: set[str] = set()
        self._started = False

    def contains(self, key: str) -> bool:
        return key in self._providers

    def register_provider(self, provider: PlatformProvider) -> None:
        key = provider.contract.key
        if key in self._providers:
            raise PlatformRegistrationError(
                f"Provider already registered for key '{key}'.",
                code="duplicate_platform_provider_key",
                detail={"provider_key": key},
            )
        self._providers[key] = provider
        if self._started:
            self._register_one(provider)
            self._boot_one(provider)

    def all(self) -> tuple[PlatformProvider, ...]:
        return self._ordered_providers()

    def state(self) -> tuple[PlatformProviderState, ...]:
        return tuple(
            PlatformProviderState(
                key=provider.contract.key,
                order=provider.contract.order,
                dependencies=provider.contract.dependencies,
                started=self._started,
                registered=provider.contract.key in self._registered,
                booted=provider.contract.key in self._booted,
            )
            for provider in self.all()
        )

    def run_register(self) -> None:
        for provider in self.all():
            self._register_one(provider)

    def run_boot(self) -> None:
        for provider in self.all():
            self._boot_one(provider)

    def start(self) -> None:
        self._started = True
        self.run_register()
        self.run_boot()

    def is_started(self) -> bool:
        return self._started

    def is_registered(self, key: str) -> bool:
        return key in self._registered

    def is_booted(self, key: str) -> bool:
        return key in self._booted

    def _register_one(self, provider: PlatformProvider) -> None:
        key = provider.contract.key
        if key in self._registered:
            return
        try:
            provider.register()
        except PlatformRegistrationError:
            raise
        except Exception as exc:
            raise PlatformRegistrationError(
                f"Provider '{key}' failed during register phase.",
                code="platform_provider_register_failed",
                detail={
                    "provider_key": key,
                    "phase": "register",
                    "error": str(exc),
                },
            ) from exc
        self._registered.add(key)

    def _boot_one(self, provider: PlatformProvider) -> None:
        key = provider.contract.key
        if key in self._booted:
            return
        if key not in self._registered:
            self._register_one(provider)
        try:
            provider.boot()
        except PlatformRegistrationError:
            raise
        except Exception as exc:
            raise PlatformRegistrationError(
                f"Provider '{key}' failed during boot phase.",
                code="platform_provider_boot_failed",
                detail={
                    "provider_key": key,
                    "phase": "boot",
                    "error": str(exc),
                },
            ) from exc
        self._booted.add(key)

    def clear(self) -> None:
        self._providers.clear()
        self._registered.clear()
        self._booted.clear()
        self._started = False

    def _ordered_providers(self) -> tuple[PlatformProvider, ...]:
        providers = self._providers
        ordered_keys = sorted(
            providers.keys(),
            key=lambda key: (providers[key].contract.order, key),
        )
        for key in ordered_keys:
            missing_dependencies = tuple(
                dependency
                for dependency in providers[key].contract.dependencies
                if dependency not in providers
            )
            if missing_dependencies:
                raise PlatformRegistrationError(
                    f"Provider '{key}' depends on missing providers.",
                    code="missing_platform_provider_dependency",
                    detail={
                        "provider_key": key,
                        "missing_dependencies": missing_dependencies,
                    },
                )
        remaining_dependencies = {
            key: set(providers[key].contract.dependencies) for key in ordered_keys
        }
        resolved: list[str] = []
        available = [key for key in ordered_keys if not remaining_dependencies[key]]
        while available:
            current = available.pop(0)
            resolved.append(current)
            for key in ordered_keys:
                if current in remaining_dependencies[key]:
                    remaining_dependencies[key].remove(current)
                    if (
                        not remaining_dependencies[key]
                        and key not in resolved
                        and key not in available
                    ):
                        available.append(key)
                        available.sort(
                            key=lambda candidate: (
                                providers[candidate].contract.order,
                                candidate,
                            )
                        )
        if len(resolved) != len(ordered_keys):
            cycle_keys = tuple(key for key in ordered_keys if key not in resolved)
            raise PlatformRegistrationError(
                "Platform provider dependency cycle detected.",
                code="platform_provider_dependency_cycle",
                detail={"cycle_keys": cycle_keys},
            )
        return tuple(providers[key] for key in resolved)


platform_provider_registry = PlatformProviderRegistry()


__all__ = [
    "PlatformProviderRegistry",
    "PlatformProviderState",
    "platform_provider_registry",
]
