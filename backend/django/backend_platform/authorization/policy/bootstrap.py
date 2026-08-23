from __future__ import annotations

import importlib
from pathlib import Path

from django.apps import apps


def ensure_global_access_capabilities_loaded() -> None:
    from backend_platform.authorization.policy.capabilities import capability_registry

    module = importlib.import_module("backend_platform.authorization.policy.capabilities")
    installer = getattr(module, "install_access_capabilities", None)
    if callable(installer):
        installer(capability_registry)


def ensure_declared_access_policy_modules_loaded() -> None:
    from backend_platform.api.errors import PlatformDeclarationError

    failures = load_declared_access_policy_modules()
    if failures:
        module_name, exc = failures[0]
        raise PlatformDeclarationError(
            f"Access policy module '{module_name}' could not be imported.",
            code="access_policy_import_failed",
            detail={"module": module_name, "error": str(exc)},
        )


def load_declared_access_policy_modules() -> tuple[tuple[str, Exception], ...]:
    failures: list[tuple[str, Exception]] = []
    for app_config in apps.get_app_configs():
        app_path = Path(app_config.path)
        for file_path in app_path.rglob("*.py"):
            if file_path.name not in {"policy.py", "policies.py", "authorization.py"}:
                continue
            module_name = _module_name_for_file(app_config.name, app_path, file_path)
            try:
                importlib.import_module(module_name)
            except Exception as exc:  # pragma: no cover - exercised via checks
                failures.append((module_name, exc))
    return tuple(failures)


def ensure_access_runtime_registered() -> None:
    ensure_global_access_capabilities_loaded()
    ensure_declared_access_policy_modules_loaded()


def _module_name_for_file(app_name: str, app_path: Path, file_path: Path) -> str:
    relative_parts = file_path.relative_to(app_path).with_suffix("").parts
    if not relative_parts:
        return app_name
    if relative_parts[-1] == "__init__":
        return ".".join((app_name, *relative_parts[:-1]))
    return ".".join((app_name, *relative_parts))


__all__ = [
    "ensure_access_runtime_registered",
    "ensure_declared_access_policy_modules_loaded",
    "ensure_global_access_capabilities_loaded",
    "load_declared_access_policy_modules",
]
