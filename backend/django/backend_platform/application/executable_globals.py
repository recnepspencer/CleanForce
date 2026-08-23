"""Identity of globals reached by one executable function."""

from __future__ import annotations

import types
from collections.abc import Callable
from dataclasses import dataclass
from dis import Instruction, get_instructions
from types import CodeType, FunctionType
from typing import cast

from backend_platform.application.identity_session import cached_object_identity

ExecutableValue = Callable[[object, frozenset[int]], object]


@dataclass(frozen=True, slots=True)
class SelectedModuleReference:
    module: types.ModuleType
    members: frozenset[str]


def loaded_global_identities(
    function: FunctionType,
    active: frozenset[int],
    executable_value: ExecutableValue,
) -> tuple[tuple[str, object], ...]:
    scope = function.__globals__
    builtins = scope.get("__builtins__", {})
    if isinstance(builtins, types.ModuleType):
        builtins = vars(builtins)
    instructions = executable_instructions(function.__code__)
    names = {
        instruction.argval
        for instruction in instructions
        if instruction.opname in {"LOAD_GLOBAL", "LOAD_NAME"}
        and isinstance(instruction.argval, str)
    }
    forbidden = names & {"globals", "locals", "vars"}
    if forbidden:
        raise TypeError(
            f"provider behavior cannot dynamically select global state: {sorted(forbidden)!r}"
        )
    return tuple(
        (
            name,
            executable_value(
                selected_module_reference(
                    _resolved_global(name, scope, builtins),
                    _loaded_attributes(instructions, name),
                ),
                active,
            ),
        )
        for name in sorted(names)
    )


def _resolved_global(name: str, scope: dict[str, object], builtins: object) -> object:
    if name in scope:
        return scope[name]
    if isinstance(builtins, dict):
        values = cast(dict[str, object], builtins)
        if name in values:
            return values[name]
    raise TypeError(f"executable global {name!r} cannot be resolved")


def selected_module_reference(
    value: object,
    members: frozenset[str],
) -> object:
    if isinstance(value, types.ModuleType):
        return SelectedModuleReference(value, members)
    return value


def loaded_reference_attributes(
    function: FunctionType,
    name: str,
) -> frozenset[str]:
    return _loaded_attributes(executable_instructions(function.__code__), name)


def executable_instructions(code: CodeType) -> tuple[Instruction, ...]:
    """Disassemble immutable bytecode once per semantic identity session."""

    return cached_object_identity(
        "bytecode_instructions",
        code,
        lambda: tuple(get_instructions(code)),
    )


def _loaded_attributes(
    instructions: tuple[object, ...],
    name: str,
) -> frozenset[str]:
    selected: set[str] = set()
    for index, instruction in enumerate(instructions[:-1]):
        opname = getattr(instruction, "opname", "")
        argval = getattr(instruction, "argval", None)
        if opname not in {"LOAD_GLOBAL", "LOAD_NAME", "LOAD_DEREF", "LOAD_FAST"}:
            continue
        if argval != name:
            continue
        chain: list[str] = []
        for following in instructions[index + 1 :]:
            following_name = getattr(following, "argval", None)
            if getattr(following, "opname", "") not in {"LOAD_ATTR", "LOAD_METHOD"}:
                break
            if isinstance(following_name, str):
                chain.append(following_name)
        if chain:
            selected.add(".".join(chain))
        else:
            following = instructions[index + 1]
            following_name = getattr(following, "argval", None)
            following_opname = getattr(following, "opname", "")
            if following_opname == "LOAD_CONST" and isinstance(following_name, str):
                selected.add(following_name)
    return frozenset(selected)


__all__ = [
    "SelectedModuleReference",
    "executable_instructions",
    "loaded_global_identities",
    "loaded_reference_attributes",
    "selected_module_reference",
]
