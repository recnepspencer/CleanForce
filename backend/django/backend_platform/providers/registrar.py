from __future__ import annotations

from typing import Any

from backend_platform.api import ModelBinder, dependency_registry, model_binder_registry
from backend_platform.api.dependencies import DependencyLifecycle
from backend_platform.jobs import register_job_handler
from backend_platform.jobs.runtime import JobHandler


class PlatformRegistrar:
    def bind_model(self, binder: ModelBinder[Any]) -> None:
        if model_binder_registry.contains(binder.contract.key):
            return
        model_binder_registry.register(binder)

    def register_job_handler(self, job_name: str, handler: JobHandler) -> None:
        register_job_handler(job_name, handler)

    def register_dependency(
        self,
        dependency_type: type[Any],
        provider: Any,
        *,
        lifecycle: DependencyLifecycle = DependencyLifecycle.TRANSIENT,
    ) -> None:
        if dependency_registry.contains(dependency_type):
            return
        dependency_registry.register(
            dependency_type,
            provider,
            lifecycle=lifecycle,
            source=f"provider:{dependency_type.__module__}.{dependency_type.__name__}",
        )


platform_registrar = PlatformRegistrar()


__all__ = [
    "PlatformRegistrar",
    "platform_registrar",
]
