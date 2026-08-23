"""Shared discovery helpers for the platform's direct Django checks."""

from __future__ import annotations

import importlib
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from django.apps import apps

from backend_platform.requests import RequestContract
from backend_platform.resources import ResourceContract


def is_test_only_import_failure(module_name: str, exc: Exception) -> bool:
    if not module_name.startswith("testing_infrastructure."):
        return False
    if not isinstance(exc, ModuleNotFoundError):
        return False
    missing_name = getattr(exc, "name", "") or ""
    return missing_name == "tests" or missing_name.startswith("tests.")


def iter_app_configs(app_configs: Sequence[Any] | None) -> tuple[Any, ...]:
    if app_configs is not None:
        return tuple(app_configs)
    return tuple(apps.get_app_configs())


def iter_python_files_for_apps(app_configs: Sequence[Any] | None) -> Iterable[Path]:
    for app_config in iter_app_configs(app_configs):
        app_path = Path(app_config.path)
        for file_path in app_path.rglob("*.py"):
            if file_path.as_posix().endswith("backend_platform/api/__init__.py"):
                continue
            yield file_path


def build_module_index(app_configs: tuple[Any, ...]) -> dict[str, Path]:
    index: dict[str, Path] = {}
    for app_config in app_configs:
        app_path = Path(app_config.path)
        for file_path in app_path.rglob("*.py"):
            relative_parts = file_path.relative_to(app_path).with_suffix("").parts
            if is_test_module_path(relative_parts):
                continue
            if not relative_parts:
                module_name = app_config.name
            elif relative_parts[-1] == "__init__":
                module_name = ".".join((app_config.name, *relative_parts[:-1]))
            else:
                module_name = ".".join((app_config.name, *relative_parts))
            index[module_name] = file_path
    return index


def is_test_module_path(relative_parts: tuple[str, ...]) -> bool:
    if not relative_parts:
        return False
    if "tests" in relative_parts:
        return True
    return relative_parts[-1].startswith("test_")


def collect_controller_actions(
    app_configs: Sequence[Any] | None,
) -> tuple[tuple[Callable[..., object], ...], tuple[tuple[str, Exception], ...]]:
    actions: list[Callable[..., object]] = []
    failures: list[tuple[str, Exception]] = []
    seen: set[int] = set()
    for module_name in build_module_index(tuple(iter_app_configs(app_configs))):
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            failures.append((module_name, exc))
            continue
        for value in vars(module).values():
            if not callable(value) or not hasattr(value, "__controller_action__"):
                continue
            value_id = id(value)
            if value_id in seen:
                continue
            seen.add(value_id)
            actions.append(value)
    return tuple(actions), tuple(failures)


def collect_declared_injectables(
    app_configs: Sequence[Any] | None,
) -> tuple[tuple[type[object], ...], tuple[tuple[str, Exception], ...]]:
    injectables: list[type[object]] = []
    failures: list[tuple[str, Exception]] = []
    seen: set[int] = set()
    for module_name in build_module_index(tuple(iter_app_configs(app_configs))):
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            failures.append((module_name, exc))
            continue
        for value in vars(module).values():
            if not isinstance(value, type):
                continue
            if getattr(value, "__dependency_injectable__", False) is not True:
                continue
            value_id = id(value)
            if value_id in seen:
                continue
            seen.add(value_id)
            injectables.append(value)
    return tuple(injectables), tuple(failures)


def iter_request_contract_subclasses() -> tuple[
    type[RequestContract[Any, Any, Any, Any, Any]], ...
]:
    discovered: list[type[RequestContract[Any, Any, Any, Any, Any]]] = []
    queue = list(RequestContract.__subclasses__())
    seen: set[type[Any]] = set()
    while queue:
        candidate = queue.pop()
        if candidate in seen:
            continue
        seen.add(candidate)
        if is_generic_request_contract_alias(candidate):
            queue.extend(candidate.__subclasses__())
            continue
        discovered.append(candidate)
        queue.extend(candidate.__subclasses__())
    discovered.sort(key=lambda item: (item.__module__, item.__name__))
    return tuple(discovered)


def is_generic_request_contract_alias(candidate: type[Any]) -> bool:
    return "[" in candidate.__name__ or candidate.__module__.startswith(
        "backend_platform.requests.kits."
    )


def iter_resource_contract_subclasses() -> tuple[type[ResourceContract[Any]], ...]:
    discovered: list[type[ResourceContract[Any]]] = []
    queue = list(ResourceContract.__subclasses__())
    seen: set[type[Any]] = set()
    while queue:
        candidate = queue.pop()
        if candidate in seen:
            continue
        seen.add(candidate)
        if is_generic_resource_contract_alias(candidate):
            queue.extend(candidate.__subclasses__())
            continue
        discovered.append(candidate)
        queue.extend(candidate.__subclasses__())
    discovered.sort(key=lambda item: (item.__module__, item.__name__))
    return tuple(discovered)


def is_generic_resource_contract_alias(candidate: type[Any]) -> bool:
    return candidate.__name__.startswith("ResourceContract[") or (
        candidate.__module__ == "backend_platform.resources.status"
    )
