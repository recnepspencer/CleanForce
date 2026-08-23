"""Runtime admission of typed method-only provider protocols."""

from __future__ import annotations

import inspect
import types
from collections.abc import Callable
from typing import Any, Protocol, Union, cast, get_args, get_origin, get_type_hints


def provider_contract_data_members(contract: type[object]) -> tuple[str, ...]:
    members: set[str] = set()
    for base in contract.__mro__:
        members.update(
            name
            for name, value in vars(base).items()
            if not name.startswith("_") and isinstance(value, property)
        )
        annotations = getattr(base, "__annotations__", {})
        members.update(name for name in annotations if not name.startswith("_"))
    return tuple(sorted(members))


def provider_contract_violations(
    provider: object,
    contract: type[object],
) -> tuple[str, ...]:
    violations: list[str] = []
    for name in _protocol_methods(contract):
        required = getattr(contract, name)
        candidate = getattr(provider, name, None)
        if not callable(candidate):
            violations.append(f"{name} (missing callable)")
        elif not _accepts_protocol_calls(required, candidate):
            violations.append(f"{name} (incompatible signature)")
    return tuple(violations)


def _protocol_methods(contract: type[object]) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                name
                for base in contract.__mro__
                if base not in {object, Protocol}
                for name, member in vars(base).items()
                if not name.startswith("_") and callable(member)
            }
        )
    )


def _accepts_protocol_calls(required: object, candidate: object) -> bool:
    required_signature = _without_receiver(inspect.signature(cast(Callable[..., object], required)))
    candidate_signature = _without_receiver(
        inspect.signature(cast(Callable[..., object], candidate))
    )
    return _annotations_compatible(required, candidate) and all(
        _binds(candidate_signature, args, keywords)
        for args, keywords in _protocol_call_shapes(required_signature)
    )


def _annotations_compatible(required: object, candidate: object) -> bool:
    required_hints = get_type_hints(cast(Callable[..., object], required))
    candidate_hints = get_type_hints(cast(Callable[..., object], candidate))
    for name, required_type in required_hints.items():
        if name == "return":
            continue
        candidate_type = candidate_hints.get(name)
        if candidate_type is None or not _assignable(required_type, candidate_type):
            return False
    required_return = required_hints.get("return")
    if required_return is None:
        return True
    candidate_return = candidate_hints.get("return")
    return candidate_return is not None and _assignable(
        candidate_return,
        required_return,
    )


def _assignable(source: object, target: object) -> bool:
    if source is target or source == target:
        return True
    if target is Any:
        return True
    if source is Any:
        return False
    source_origin = get_origin(source)
    target_origin = get_origin(target)
    union_origins = {Union, types.UnionType}
    if source_origin in union_origins:
        return all(_assignable(item, target) for item in get_args(source))
    if target_origin in union_origins:
        return any(_assignable(source, item) for item in get_args(target))
    if source_origin is not None or target_origin is not None:
        if source_origin is not target_origin:
            return False
        return get_args(source) == get_args(target)
    if isinstance(source, type) and isinstance(target, type):
        try:
            return issubclass(source, target)
        except TypeError:
            return False
    return False


def _without_receiver(signature: inspect.Signature) -> inspect.Signature:
    parameters = tuple(signature.parameters.values())
    if parameters and parameters[0].name in {"self", "cls"}:
        parameters = parameters[1:]
    return signature.replace(parameters=parameters)


def _protocol_call_shapes(
    signature: inspect.Signature,
) -> tuple[tuple[tuple[object, ...], dict[str, object]], ...]:
    sentinel = object()
    positional: list[object] = []
    keywords: dict[str, object] = {}
    keyword_style_positionals: list[object] = []
    keyword_style: dict[str, object] = {}
    minimum_positionals: list[object] = []
    minimum_keywords: dict[str, object] = {}
    for parameter in signature.parameters.values():
        required = parameter.default is inspect.Parameter.empty
        if parameter.kind is inspect.Parameter.POSITIONAL_ONLY:
            positional.append(sentinel)
            keyword_style_positionals.append(sentinel)
            if required:
                minimum_positionals.append(sentinel)
        elif parameter.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD:
            positional.append(sentinel)
            keyword_style[parameter.name] = sentinel
            if required:
                minimum_positionals.append(sentinel)
        elif parameter.kind is inspect.Parameter.KEYWORD_ONLY:
            keywords[parameter.name] = sentinel
            keyword_style[parameter.name] = sentinel
            if required:
                minimum_keywords[parameter.name] = sentinel
        elif parameter.kind is inspect.Parameter.VAR_POSITIONAL:
            positional.append(sentinel)
        elif parameter.kind is inspect.Parameter.VAR_KEYWORD:
            keywords["__protocol_extra__"] = sentinel
            keyword_style["__protocol_extra__"] = sentinel
    return (
        (tuple(minimum_positionals), minimum_keywords),
        (tuple(positional), keywords),
        (tuple(keyword_style_positionals), keyword_style),
    )


def _binds(
    signature: inspect.Signature,
    args: tuple[object, ...],
    keywords: dict[str, object],
) -> bool:
    try:
        signature.bind(*args, **keywords)
    except TypeError:
        return False
    return True


__all__ = ["provider_contract_data_members", "provider_contract_violations"]
