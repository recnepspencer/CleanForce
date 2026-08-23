"""Stable semantic identities for configured runtime providers.

An adapter's Python class identifies its implementation, not its configured
behavior.  Two instances of one fact-loader class may grant different
capabilities; treating them as the same deployment makes world admission and
transport provenance decorative.

Stateful providers therefore declare only the immutable configuration that can
change their behavior.  Mutable runtime state (recorded events, caches, open
connections) is deliberately excluded.  The platform owns canonicalization and
the implementation identity, so providers cannot substitute an arbitrary
digest for the configuration they expose.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import MutableMapping, MutableSequence, MutableSet
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol, cast
from uuid import UUID

from backend_platform.application.executable_semantics import (
    ExecutableSemanticsInvalid,
    type_implementation_identity,
)
from backend_platform.application.identity_session import cached_object_identity

type SemanticScalar = None | bool | int | float | str
type SemanticValue = SemanticScalar | tuple[SemanticValue, ...]
type SemanticConfiguration = tuple[tuple[str, SemanticValue], ...]


class SemanticProvider(Protocol):
    def semantic_configuration(self) -> SemanticConfiguration: ...


@dataclass(frozen=True, slots=True)
class ProviderSemanticIdentity:
    implementation: str
    implementation_digest: str
    configuration_digest: str


@dataclass(frozen=True, slots=True)
class ProviderDeclaration:
    """Compile-time provider slot carrying no executable runtime behavior."""

    provider_key: str


class ProviderSemanticConfigurationMissing(TypeError):
    pass


class ProviderSemanticConfigurationInvalid(TypeError):
    pass


def provider_semantic_identity(provider: object) -> ProviderSemanticIdentity:
    """Return the behavior-bearing identity of one provider instance.

    Stateless instances need no declaration.  Any instance with visible state
    must separate immutable semantic configuration from mutable runtime state
    through ``semantic_configuration``.  This makes omission fail closed while
    keeping truly stateless adapters terse.
    """

    return cached_object_identity(
        "provider",
        provider,
        lambda: _provider_semantic_identity(provider),
    )


def _provider_semantic_identity(provider: object) -> ProviderSemanticIdentity:
    configuration_method = getattr(provider, "semantic_configuration", None)
    if callable(configuration_method):
        configuration = _normalize_configuration(configuration_method())
        _require_classified_state(provider, configuration)
    elif _has_instance_state(provider):
        raise ProviderSemanticConfigurationMissing(
            f"configured provider {_type_id(type(provider))} must declare semantic_configuration()"
        )
    else:
        configuration = ()
    implementation = type(provider)
    try:
        implementation_digest = type_implementation_identity(implementation)
    except ExecutableSemanticsInvalid as error:
        raise ProviderSemanticConfigurationInvalid(str(error)) from error
    return ProviderSemanticIdentity(
        implementation=_type_id(implementation),
        implementation_digest=implementation_digest,
        configuration_digest=_normalized_configuration_digest(configuration),
    )


def semantic_configuration_digest(value: object) -> str:
    """Digest an explicit immutable configuration without classifying runtime state."""

    return _normalized_configuration_digest(_normalize_configuration(value))


def semantic_value(value: object) -> SemanticValue:
    """Normalize an explicitly declared semantic value or refuse it.

    Lists, mappings, arbitrary objects, and repr fallbacks are excluded because
    their ordering, mutation, or process-specific representation would make an
    application identity unstable without making it more truthful.
    """

    if isinstance(value, float) and not math.isfinite(value):
        raise ProviderSemanticConfigurationInvalid("semantic configuration floats must be finite")
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Enum):
        return semantic_value(cast(object, value.value))
    if isinstance(value, tuple):
        members = cast(tuple[object, ...], value)
        return tuple(semantic_value(member) for member in members)
    raise ProviderSemanticConfigurationInvalid(
        f"semantic configuration cannot contain {type(value).__name__}"
    )


def _normalize_configuration(value: object) -> SemanticConfiguration:
    if not isinstance(value, tuple):
        raise ProviderSemanticConfigurationInvalid(
            "semantic_configuration() must return a tuple of (name, value) pairs"
        )
    normalized: list[tuple[str, SemanticValue]] = []
    for member in cast(tuple[object, ...], value):
        if not isinstance(member, tuple):
            raise ProviderSemanticConfigurationInvalid(
                "semantic configuration members must be (str, value) pairs"
            )
        pair = cast(tuple[object, ...], member)
        if len(pair) != 2 or not isinstance(pair[0], str):
            raise ProviderSemanticConfigurationInvalid(
                "semantic configuration members must be (str, value) pairs"
            )
        name, configured = cast(tuple[str, object], pair)
        if not name:
            raise ProviderSemanticConfigurationInvalid(
                "semantic configuration names cannot be empty"
            )
        normalized.append((name, semantic_value(configured)))
    names = [name for name, _ in normalized]
    if len(names) != len(set(names)):
        raise ProviderSemanticConfigurationInvalid("semantic configuration names must be unique")
    return tuple(sorted(normalized))


def _normalized_configuration_digest(configuration: SemanticConfiguration) -> str:
    encoded = json.dumps(configuration, separators=(",", ":"), ensure_ascii=True).encode()
    return hashlib.sha256(encoded).hexdigest()


def _has_instance_state(provider: object) -> bool:
    values = getattr(provider, "__dict__", None)
    if isinstance(values, dict) and values:
        return True
    slots = getattr(type(provider), "__slots__", ())
    if isinstance(slots, str):
        slots = (slots,)
    return any(hasattr(provider, name) for name in slots if name not in {"__weakref__", "__dict__"})


def _require_classified_state(
    provider: object,
    configuration: SemanticConfiguration,
) -> None:
    state = set(_instance_field_names(provider))
    configured = dict(configuration)
    classified: set[str] = set()
    for name, expected in configured.items():
        field = _configured_field(name, state)
        if field is None:
            raise ProviderSemanticConfigurationInvalid(
                f"semantic configuration {name!r} names no instance field"
            )
        classified.add(field)
        actual = _state_semantic_value(getattr(provider, field))
        if actual != expected:
            raise ProviderSemanticConfigurationInvalid(
                f"semantic configuration {name!r} does not match instance field {field!r}"
            )
    missing = {
        name for name in state - classified if not _is_runtime_state(getattr(provider, name))
    }
    if missing:
        raise ProviderSemanticConfigurationMissing(
            f"configured provider {_type_id(type(provider))} leaves instance fields "
            f"unclassified: {sorted(missing)!r}"
        )


def _is_runtime_state(value: object) -> bool:
    if isinstance(value, (MutableMapping, MutableSequence, MutableSet)):
        return True
    value_type = type(value)
    return value_type.__module__ == "_thread" and value_type.__name__ in {
        "lock",
        "RLock",
    }


def _instance_field_names(provider: object) -> tuple[str, ...]:
    values = getattr(provider, "__dict__", None)
    names: set[str] = set(cast(dict[str, object], values)) if isinstance(values, dict) else set()
    slots = getattr(type(provider), "__slots__", ())
    slot_names = (slots,) if isinstance(slots, str) else cast(tuple[str, ...], slots)
    names.update(
        name
        for name in slot_names
        if name not in {"__weakref__", "__dict__"} and hasattr(provider, name)
    )
    return tuple(sorted(names))


def _configured_field(name: str, state: set[str]) -> str | None:
    candidates = tuple(item for item in (name, f"_{name}") if item in state)
    if len(candidates) > 1:
        raise ProviderSemanticConfigurationInvalid(
            f"semantic configuration {name!r} ambiguously matches {candidates!r}"
        )
    return candidates[0] if candidates else None


def _state_semantic_value(value: object) -> SemanticValue:
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, frozenset):
        members = cast(frozenset[object], value)
        return tuple(sorted((semantic_value(item) for item in members), key=repr))
    configuration_method = getattr(value, "semantic_configuration", None)
    if callable(configuration_method):
        return (
            _type_id(type(value)),
            _normalized_configuration_digest(_normalize_configuration(configuration_method())),
        )
    return semantic_value(value)


def _type_id(value: type[object]) -> str:
    return f"{value.__module__}.{value.__qualname__}"


__all__ = [
    "ProviderSemanticConfigurationInvalid",
    "ProviderSemanticConfigurationMissing",
    "ProviderDeclaration",
    "ProviderSemanticIdentity",
    "SemanticConfiguration",
    "SemanticProvider",
    "SemanticValue",
    "provider_semantic_identity",
    "semantic_configuration_digest",
    "semantic_value",
]
