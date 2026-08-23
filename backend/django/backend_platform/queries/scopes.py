from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from django.db.models import Model, QuerySet

ModelT = TypeVar("ModelT", bound=Model)


@dataclass(frozen=True, slots=True)
class QueryScope(Generic[ModelT]):
    name: str
    apply: Callable[[QuerySet[ModelT]], QuerySet[ModelT]]

    def __call__(self, queryset: QuerySet[ModelT]) -> QuerySet[ModelT]:
        return self.apply(queryset)


def scope(
    name: str,
    apply: Callable[[QuerySet[ModelT]], QuerySet[ModelT]],
) -> QueryScope[ModelT]:
    return QueryScope(name=name, apply=apply)


def optional_scope(
    name: str,
    *,
    enabled: bool,
    apply: Callable[[QuerySet[ModelT]], QuerySet[ModelT]],
) -> QueryScope[ModelT]:
    if enabled:
        return QueryScope(name=name, apply=apply)
    return QueryScope(name=f"{name}:noop", apply=lambda queryset: queryset)


__all__ = ["ModelT", "QueryScope", "optional_scope", "scope"]
