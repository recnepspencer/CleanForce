"""Semantic identity for first-party modules reached by provider behavior."""

from __future__ import annotations

import inspect
import types
from collections.abc import Callable
from types import FunctionType

from backend_platform.application.executable_values import ExecutableSemanticsInvalid

ExecutableValue = Callable[[object, frozenset[int]], object]
FirstPartyModule = Callable[[str], bool]


class ModuleIdentityContext:
    def __init__(
        self,
        executable_value: ExecutableValue,
        is_first_party_module: FirstPartyModule,
    ) -> None:
        self.executable_value = executable_value
        self.is_first_party_module = is_first_party_module


def module_implementation_identity(
    module: types.ModuleType,
    active: frozenset[int],
    context: ModuleIdentityContext,
    selected_members: frozenset[str] | None = None,
) -> tuple[object, ...]:
    """Bind only module members selected by provider bytecode plus module hooks."""

    if id(module) in active:
        return "module", module.__name__, "recursive"
    nested = active | {id(module)}
    if selected_members is not None:
        return _selected_module_identity(module, selected_members, nested, context.executable_value)
    members: list[tuple[str, object]] = []
    for name, value in sorted(vars(module).items()):
        hooks = {"__getattr__", "__dir__"}
        if selected_members is not None and name not in selected_members | hooks:
            continue
        if name in hooks and not _semantic_member(value, context.is_first_party_module):
            continue
        if selected_members is None and (
            name.startswith("__") or not _semantic_member(value, context.is_first_party_module)
        ):
            continue
        try:
            identity = context.executable_value(value, nested)
        except ExecutableSemanticsInvalid as error:
            raise ExecutableSemanticsInvalid(
                f"module {module.__name__!r} member {name!r}: {error}"
            ) from error
        members.append((name, identity))
    return "module", module.__name__, tuple(members)


def _selected_module_identity(
    module: types.ModuleType,
    selected_members: frozenset[str],
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> tuple[object, ...]:
    members: list[tuple[str, object]] = []
    paths = set(selected_members)
    paths.update(name for name in ("__getattr__", "__dir__") if name in vars(module))
    for path in sorted(paths):
        value: object = module
        path_identities: list[tuple[str, object]] = []
        try:
            path_parts = path.split(".")
            for index, name in enumerate(path_parts):
                value = inspect.getattr_static(value, name)
                if not isinstance(value, types.ModuleType) or index == len(path_parts) - 1:
                    path_identities.append(
                        (
                            ".".join(path_parts[: index + 1]),
                            executable_value(value, active),
                        )
                    )
            identity = tuple(path_identities)
        except AttributeError as error:
            if "__getattr__" in vars(module):
                members.append((path, ("dynamic_module_member", module.__name__, path)))
                continue
            if module.__name__.startswith("django."):
                members.append((path, ("framework_dynamic_member", module.__name__, path)))
                continue
            raise ExecutableSemanticsInvalid(
                f"module {module.__name__!r} member {path!r}: {error}"
            ) from error
        except ExecutableSemanticsInvalid as error:
            raise ExecutableSemanticsInvalid(
                f"module {module.__name__!r} member {path!r}: {error}"
            ) from error
        members.append((path, identity))
    return "module", module.__name__, tuple(members)


def _semantic_member(value: object, is_first_party_module: FirstPartyModule) -> bool:
    if isinstance(value, (dict, list, set, tuple, frozenset)):
        return True
    if isinstance(value, FunctionType):
        return is_first_party_module(value.__module__)
    if isinstance(value, type):
        return is_first_party_module(value.__module__)
    if isinstance(value, types.ModuleType):
        return is_first_party_module(value.__name__)
    if is_first_party_module(type(value).__module__):
        return True
    return value is None or isinstance(value, (bool, int, float, complex, str, bytes))


__all__ = ["ModuleIdentityContext", "module_implementation_identity"]
