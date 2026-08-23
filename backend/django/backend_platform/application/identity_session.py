"""Request-scoped reuse for expensive semantic identity proofs.

The compiler deliberately recomputes identities at every external admission
boundary so a mutated Python object cannot inherit an earlier proof.  One
synchronous compilation, however, crosses many internal consumers that all
inspect the exact same immutable objects.  This session preserves those proofs
only for that dynamic extent and discards them before control returns to the
caller.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TypeVar, cast

IdentityT = TypeVar("IdentityT")


@dataclass(slots=True)
class _SemanticIdentitySession:
    objects: dict[str, dict[int, tuple[object, object]]] = field(
        default_factory=lambda: _object_identities()
    )
    types: dict[str, dict[type[object], object]] = field(default_factory=lambda: _type_identities())


def _object_identities() -> dict[str, dict[int, tuple[object, object]]]:
    return {}


def _type_identities() -> dict[str, dict[type[object], object]]:
    return {}


_CURRENT: ContextVar[_SemanticIdentitySession | None] = ContextVar(
    "compiled_semantic_identity_session",
    default=None,
)


@contextmanager
def semantic_identity_session() -> Iterator[None]:
    """Share identity proofs across one nested compiler operation."""

    if _CURRENT.get() is not None:
        yield
        return
    token = _CURRENT.set(_SemanticIdentitySession())
    try:
        yield
    finally:
        _CURRENT.reset(token)


def cached_object_identity(
    namespace: str,
    value: object,
    compute: Callable[[], IdentityT],
) -> IdentityT:
    session = _CURRENT.get()
    if session is None:
        return compute()
    identities = session.objects.setdefault(namespace, {})
    cached = identities.get(id(value))
    if cached is not None and cached[0] is value:
        return cast(IdentityT, cached[1])
    identity = compute()
    identities[id(value)] = (value, identity)
    return identity


def cached_type_identity(
    namespace: str,
    value: type[object],
    compute: Callable[[], IdentityT],
) -> IdentityT:
    session = _CURRENT.get()
    if session is None:
        return compute()
    identities = session.types.setdefault(namespace, {})
    if value in identities:
        return cast(IdentityT, identities[value])
    identity = compute()
    identities[value] = identity
    return identity


__all__ = [
    "cached_object_identity",
    "cached_type_identity",
    "semantic_identity_session",
]
