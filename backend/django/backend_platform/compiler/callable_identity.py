"""Stable semantic identity for handlers, policies, and bound callables."""

from __future__ import annotations

import types
from types import CodeType
from typing import cast

from backend_platform.application.executable_globals import executable_instructions
from backend_platform.application.executable_semantics import annotation_identity, code_identity
from backend_platform.application.semantics import (
    ProviderSemanticConfigurationInvalid,
    ProviderSemanticConfigurationMissing,
    provider_semantic_identity,
    semantic_value,
)
from backend_platform.operations.definitions import ProblemDefinition


def callable_identity(value: object) -> tuple[object, ...]:
    """Return deterministic identity for executable behavior and its inputs.

    Function bytecode alone is insufficient: a function can delegate to a
    module helper or read a module constant without changing its own code.  The
    loaded globals are therefore part of the identity, just like defaults and
    closure captures. Recursive helpers are represented by their stable name
    at the cycle edge rather than traversed forever.
    """

    return _callable_identity(value, frozenset())


FIRST_PARTY_ROOTS = (
    "backend_platform",
    "config",
    "cleanforce_identity",
    "testing_infrastructure",
    "tests",
)
"""Where the traversal keeps walking.

Beyond these roots a callable is identified by its own bytecode and stopped
there. `callgraph` already draws this boundary for reachability and for the same
reason: what a first-party function delegates to is part of the behavior under
compilation, while `dataclasses.replace` is fixed by the interpreter and cannot
differ between two deployments in one process.

Walking further was not merely wasteful, it was wrong. A foreign function's
globals hold objects the platform deliberately refuses to canonicalize —
`dataclasses.MISSING` is a bare sentinel instance — so any first-party callable
that used an ordinary stdlib helper became unidentifiable, and the compiler
reported it as a defective declaration rather than as its own traversal
overreaching.

The boundary is drawn by `_is_first_party`, which fails closed: see its docstring
for why an unplaceable module must be walked rather than skipped.
"""


def _callable_identity(value: object, active: frozenset[int]) -> tuple[object, ...]:
    identity = _callable_name(value)
    if id(value) in active:
        return identity, "recursive"
    nested_active = active | {id(value)}
    code = getattr(value, "__code__", None)
    if not isinstance(code, CodeType):
        return identity, "native", _bound_identity(value)
    if not _is_first_party(value):
        return identity, code_identity(code), "external"
    return (
        identity,
        code_identity(code),
        _defaults(value),
        _keyword_defaults(value),
        _captured_values(value, code, nested_active),
        _loaded_globals(value, code, nested_active),
        _bound_identity(value),
        _annotations(value),
    )


def callable_identity_error(value: object) -> str | None:
    """Return the stable compiler refusal for an unidentifiable callable."""

    try:
        callable_identity(value)
    except (ProviderSemanticConfigurationInvalid, ProviderSemanticConfigurationMissing) as error:
        return str(error)
    return None


def _defaults(value: object) -> tuple[object, ...]:
    defaults = cast(tuple[object, ...], getattr(value, "__defaults__", None) or ())
    return tuple(_semantic_value(member) for member in defaults)


def _keyword_defaults(value: object) -> tuple[tuple[str, object], ...]:
    defaults = cast(dict[str, object], getattr(value, "__kwdefaults__", None) or {})
    return tuple(sorted((name, _semantic_value(member)) for name, member in defaults.items()))


def _captured_values(
    value: object,
    code: CodeType,
    active: frozenset[int],
) -> tuple[tuple[str, object], ...]:
    closure = cast(tuple[object, ...], getattr(value, "__closure__", None) or ())
    return tuple(
        (name, _semantic_value(cell.cell_contents, active))
        for name, cell in zip(code.co_freevars, closure, strict=True)
    )


def _loaded_globals(
    value: object,
    code: CodeType,
    active: frozenset[int],
) -> tuple[tuple[str, object], ...]:
    scope = cast(dict[str, object], getattr(value, "__globals__", None) or {})
    names = {
        instruction.argval
        for instruction in executable_instructions(code)
        if instruction.opname in {"LOAD_GLOBAL", "LOAD_NAME"}
        and isinstance(instruction.argval, str)
        and instruction.argval in scope
    }
    return tuple((name, _semantic_value(scope[name], active)) for name in sorted(names))


def _bound_identity(value: object) -> tuple[str, str, str] | None:
    owner = getattr(value, "__self__", None)
    if owner is None and not isinstance(getattr(value, "__code__", None), CodeType):
        owner = value
    if owner is None or isinstance(owner, type):
        return None
    identity = provider_semantic_identity(owner)
    return (
        identity.implementation,
        identity.implementation_digest,
        identity.configuration_digest,
    )


def _annotations(value: object) -> tuple[tuple[str, object], ...]:
    annotations = cast(dict[str, object], getattr(value, "__annotations__", None) or {})
    return tuple(
        sorted((name, annotation_identity(annotation)) for name, annotation in annotations.items())
    )


def _semantic_value(value: object, active: frozenset[int] = frozenset()) -> object:
    if isinstance(value, type):
        return "type", _type_id(value)
    if isinstance(value, types.ModuleType):
        return "module", value.__name__
    if callable(value):
        return "callable", _callable_identity(value, active)
    if isinstance(value, ProblemDefinition):
        return (
            "problem_definition",
            str(value.identity),
            value.status,
            _type_id(value.payload),
            value.code,
        )
    return semantic_value(value)


def _type_id(value: type[object]) -> str:
    return f"{value.__module__}.{value.__qualname__}"


def _is_first_party(value: object) -> bool:
    """Whether the traversal should keep walking into `value`.

    Ambiguity fails closed. A module that cannot be placed is not evidence of
    foreignness, and treating it as foreign silently drops the callable's
    captured values and loaded globals from its identity — two evaluators
    differing only in configuration would then digest identically, which is the
    one thing an application identity exists to prevent. `__module__` comes from
    the defining scope's `__name__`, so a callable built with a bare globals dict
    reports none at all; only a module that is present *and* outside the
    first-party roots stops the walk.
    """

    module = getattr(value, "__module__", None)
    if not isinstance(module, str) or not module:
        return True
    return module.startswith(FIRST_PARTY_ROOTS)


def _callable_name(value: object) -> str:
    module = getattr(value, "__module__", None) or type(value).__module__
    qualname = getattr(value, "__qualname__", None) or type(value).__qualname__
    return f"{module}.{qualname}"


__all__ = ["FIRST_PARTY_ROOTS", "callable_identity", "callable_identity_error"]
