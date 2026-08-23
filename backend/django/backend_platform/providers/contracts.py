from __future__ import annotations

from typing import ClassVar, Protocol

from backend_platform.contracts import StrictContract


class PlatformProviderContract(StrictContract):
    key: str
    order: int = 0
    dependencies: tuple[str, ...] = ()


class PlatformProvider(Protocol):
    contract: PlatformProviderContract

    def register(self) -> None: ...

    def boot(self) -> None: ...


class DeclaresPlatformProvider(Protocol):
    platform_provider: ClassVar[str]


class PlatformProviderBase:
    contract = PlatformProviderContract(key="platform.provider.base")

    @property
    def registrar(self):  # type: ignore[no-untyped-def]
        from backend_platform.providers.registrar import platform_registrar

        return platform_registrar

    def register(self) -> None:
        self.register_bindings()

    def boot(self) -> None:
        self.boot_runtime()

    def register_bindings(self) -> None:
        return None

    def boot_runtime(self) -> None:
        return None


__all__ = [
    "DeclaresPlatformProvider",
    "PlatformProvider",
    "PlatformProviderBase",
    "PlatformProviderContract",
]
