from __future__ import annotations

from django.apps import apps
from django.utils.module_loading import import_string

from backend_platform.providers.registry import platform_provider_registry


def register_declared_platform_providers() -> None:
    for app_config in apps.get_app_configs():
        provider_path = getattr(app_config, "platform_provider", None)
        if provider_path is None:
            continue
        provider_type = import_string(provider_path)
        provider = provider_type()
        if platform_provider_registry.contains(provider.contract.key):
            continue
        platform_provider_registry.register_provider(provider)


def start_platform_providers() -> None:
    register_declared_platform_providers()
    platform_provider_registry.start()


def register_platform_providers() -> None:
    register_declared_platform_providers()
    platform_provider_registry.run_register()


def boot_platform_providers() -> None:
    register_declared_platform_providers()
    platform_provider_registry.run_boot()


__all__ = [
    "boot_platform_providers",
    "register_declared_platform_providers",
    "register_platform_providers",
    "start_platform_providers",
]
