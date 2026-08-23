"""Deterministic identities for Python implementation code.

Qualified names locate behavior but do not identify it: changing a method body
without renaming its class must change the compiled application identity.  This
module canonicalizes executable code without filenames, line numbers, memory
addresses, or hash-order-dependent representations.
"""

from __future__ import annotations

import operator
import types
from contextvars import ContextVar
from types import FunctionType
from typing import cast

from backend_platform.application.executable_annotations import (
    annotation_identity,
    annotations_identity,
)
from backend_platform.application.executable_globals import (
    SelectedModuleReference,
    loaded_global_identities,
    loaded_reference_attributes,
    selected_module_reference,
)
from backend_platform.application.executable_modules import (
    ModuleIdentityContext,
    module_implementation_identity,
)
from backend_platform.application.executable_runtime import (
    ExecutableIdentityContext,
    first_party_instance_identity,
    instance_state,
    is_first_party_module,
    is_framework_runtime_handle,
    stdlib_sentinel,
)
from backend_platform.application.executable_types import (
    TypeIdentityContext,
)
from backend_platform.application.executable_types import (
    type_implementation_identity as executable_type_identity,
)
from backend_platform.application.executable_values import (
    ExecutableSemanticsInvalid,
    canonical_code_constant,
    canonical_code_constants,
    canonical_literal,
    code_identity,
    nested_active,
    type_id,
)
from backend_platform.application.identity_session import cached_type_identity


def function_implementation_identity(function: FunctionType) -> tuple[object, ...]:
    return _function_implementation_identity(
        function,
        frozenset(),
    )


def _function_implementation_identity(
    function: FunctionType,
    active: frozenset[int],
) -> tuple[object, ...]:
    function_name = _callable_id(function)
    if id(function) in active:
        return function_name, "recursive"
    nested_active = active | {id(function)}
    closure = cast(tuple[object, ...], function.__closure__ or ())
    captured = tuple(
        _executable_value(
            selected_module_reference(
                cell.cell_contents,
                loaded_reference_attributes(function, name),
            ),
            nested_active,
        )
        for name, cell in zip(function.__code__.co_freevars, closure, strict=True)
    )
    return (
        function_name,
        code_identity(function.__code__),
        _default_identities(function, nested_active),
        tuple(
            sorted(
                (
                    name,
                    _executable_value(
                        selected_module_reference(
                            value,
                            loaded_reference_attributes(function, name),
                        ),
                        nested_active,
                    ),
                )
                for name, value in (function.__kwdefaults__ or {}).items()
            )
        ),
        captured,
        loaded_global_identities(function, nested_active, _executable_value),
        annotations_identity(function.__annotations__),
    )


def type_implementation_identity(implementation: type[object]) -> str:
    return cached_type_identity(
        "provider_implementation",
        implementation,
        lambda: _type_implementation_identity(implementation, frozenset()),
    )


def _type_implementation_identity(
    implementation: type[object],
    active: frozenset[int],
) -> str:
    return executable_type_identity(implementation, active, _TYPE_IDENTITY_CONTEXT)


def _default_identities(
    function: FunctionType,
    active: frozenset[int],
) -> tuple[object, ...]:
    defaults = function.__defaults__ or ()
    names = function.__code__.co_varnames[
        function.__code__.co_argcount - len(defaults) : function.__code__.co_argcount
    ]
    return tuple(
        _executable_value(
            selected_module_reference(
                value,
                loaded_reference_attributes(function, name),
            ),
            active,
        )
        for name, value in zip(names, defaults, strict=True)
    )


def _executable_value(
    value: object,
    active: frozenset[int],
) -> object:
    if isinstance(value, SelectedModuleReference):
        return _module_value(value.module, value.members, active)
    sentinel = stdlib_sentinel(value)
    if sentinel is not None:
        return sentinel
    if isinstance(value, ContextVar):
        return "context_variable", value.name
    callable_identity = _callable_value(value, active)
    if callable_identity is not None:
        return callable_identity
    if isinstance(value, type) and is_first_party_module(value.__module__):
        return (
            "type_implementation",
            type_id(value),
            _type_implementation_identity(value, active),
        )
    if isinstance(value, types.ModuleType):
        return _module_value(value, frozenset(), active)
    return _stateful_value(value, active)


def _callable_value(
    value: object,
    active: frozenset[int],
) -> object | None:
    if isinstance(value, FunctionType):
        if is_first_party_module(value.__module__):
            return "function", _function_implementation_identity(value, active)
        return "external_function", _callable_id(value), code_identity(value.__code__)
    if isinstance(value, types.MethodType):
        function = value.__func__
        owner = type(value.__self__)
        identity: tuple[object, ...] = (
            "bound_method",
            type_id(owner),
            _callable_id(function),
            code_identity(function.__code__),
        )
        if is_first_party_module(owner.__module__):
            identity += (
                first_party_instance_identity(
                    value.__self__,
                    owner,
                    active,
                    _IDENTITY_CONTEXT,
                ),
            )
        elif is_framework_runtime_handle(owner):
            identity += (("framework_runtime_handle", type_id(owner)),)
        elif instance_state(value.__self__, owner):
            raise ExecutableSemanticsInvalid(
                "provider behavior reaches a configured external bound method; "
                "declare explicit semantic configuration instead"
            )
        return identity
    if isinstance(value, property):
        return (
            "property",
            tuple(
                (role, _function_implementation_identity(function, active))
                for role, function in (
                    ("getter", value.fget),
                    ("setter", value.fset),
                    ("deleter", value.fdel),
                )
                if isinstance(function, FunctionType)
            ),
        )
    if isinstance(value, types.BuiltinFunctionType):
        return "builtin", _callable_id(value)
    if isinstance(value, operator.itemgetter):
        _constructor, arguments = value.__reduce__()
        return "operator.itemgetter", canonical_literal(arguments)
    return None


def _stateful_value(value: object, active: frozenset[int]) -> object:
    value_type = type(value)
    if is_first_party_module(value_type.__module__):
        return first_party_instance_identity(
            value,
            value_type,
            active,
            _IDENTITY_CONTEXT,
        )
    if is_framework_runtime_handle(value_type):
        return "framework_runtime_handle", type_id(value_type)
    collection = _collection_identity(value, active)
    if collection is not None:
        return collection
    try:
        return canonical_literal(value)
    except ExecutableSemanticsInvalid as error:
        raise ExecutableSemanticsInvalid(
            "provider behavior reaches an opaque external object; declare explicit "
            "semantic configuration instead"
        ) from error


def _collection_identity(
    value: object,
    active: frozenset[int],
) -> object | None:
    if isinstance(value, dict):
        mapping = cast(dict[object, object], value)
        nested = nested_active(mapping, active)
        members = tuple(
            (
                canonical_literal(key),
                _executable_value(member, nested),
            )
            for key, member in mapping.items()
        )
        return "mapping", tuple(sorted(members, key=repr))
    if isinstance(value, list):
        sequence = cast(list[object], value)
        nested = nested_active(sequence, active)
        members = tuple(_executable_value(member, nested) for member in sequence)
        return "list", members
    if isinstance(value, set):
        values = cast(set[object], value)
        nested = nested_active(values, active)
        members = tuple(_executable_value(member, nested) for member in values)
        return "set", tuple(sorted(members, key=repr))
    return None


def _module_value(
    module: types.ModuleType,
    selected_members: frozenset[str],
    active: frozenset[int],
) -> object:
    if not selected_members and not is_first_party_module(module.__name__):
        raise ExecutableSemanticsInvalid(
            f"provider behavior reaches module {module.__name__!r} dynamically; "
            "declare the selected behavior or configuration explicitly"
        )
    return module_implementation_identity(
        module,
        active,
        ModuleIdentityContext(_executable_value, is_first_party_module),
        selected_members or None,
    )


def _callable_id(value: object) -> str:
    module = getattr(value, "__module__", None) or type(value).__module__
    qualname = getattr(value, "__qualname__", None) or type(value).__qualname__
    return f"{module}.{qualname}"


_TYPE_IDENTITY_CONTEXT = TypeIdentityContext(
    executable_value=_executable_value,
    function_identity=_function_implementation_identity,
    is_first_party_module=is_first_party_module,
)
_IDENTITY_CONTEXT = ExecutableIdentityContext(
    type_identity=_type_implementation_identity,
    executable_value=_executable_value,
)


__all__ = [
    "ExecutableSemanticsInvalid",
    "annotation_identity",
    "canonical_code_constant",
    "canonical_code_constants",
    "canonical_literal",
    "code_identity",
    "function_implementation_identity",
    "type_implementation_identity",
]
