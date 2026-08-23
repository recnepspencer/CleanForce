from __future__ import annotations

from collections.abc import Iterable
from typing import Generic, Self, TypeVar

from django.db.models import Model, Prefetch, Q, QuerySet

from backend_platform.queries.ordering import order_by_fields
from backend_platform.queries.pagination import QueryPagination
from backend_platform.queries.relations import relation_lookups
from backend_platform.queries.scopes import QueryScope

ModelT = TypeVar("ModelT", bound=Model)


class QueryChain(Generic[ModelT]):
    def __init__(
        self,
        queryset: QuerySet[ModelT],
        *,
        steps: Iterable[str] = (),
    ) -> None:
        self._queryset = queryset
        self._steps = tuple(steps)

    @property
    def queryset(self) -> QuerySet[ModelT]:
        return self._queryset

    @property
    def steps(self) -> tuple[str, ...]:
        return self._steps

    def where(self, *conditions: Q, **lookups: object) -> Self:
        queryset = self._queryset.filter(*conditions, **lookups)
        return self._clone(queryset, f"where:{_describe_lookup_keys(lookups, conditions)}")

    def has(
        self,
        relation: str,
        *,
        distinct: bool = False,
        **lookups: object,
    ) -> Self:
        queryset = self._queryset.filter(**relation_lookups(relation, **lookups))
        if distinct:
            queryset = queryset.distinct()
        return self._clone(
            queryset,
            f"has:{relation}{':distinct' if distinct else ''}",
        )

    def scope(self, query_scope: QueryScope[ModelT]) -> Self:
        queryset = query_scope(self._queryset)
        return self._clone(queryset, f"scope:{query_scope.name}")

    def visible_to(self, query_scope: QueryScope[ModelT]) -> Self:
        queryset = query_scope(self._queryset)
        return self._clone(queryset, f"visible_to:{query_scope.name}")

    def order_by(
        self,
        *fields: str,
        tie_breaker: str | tuple[str, ...] | None = None,
    ) -> Self:
        ordering = order_by_fields(*fields, tie_breaker=tie_breaker)
        queryset = self._queryset.order_by(*ordering)
        return self._clone(queryset, f"order_by:{','.join(ordering)}")

    def distinct(self) -> Self:
        return self._clone(self._queryset.distinct(), "distinct")

    def paginate(
        self,
        *,
        limit: int | None = None,
        offset: int | None = None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> Self:
        if page is not None or page_size is not None:
            if page is None or page_size is None:
                raise ValueError("page and page_size must be provided together.")
            pagination = QueryPagination.from_page(page=page, page_size=page_size)
        else:
            pagination = QueryPagination(limit=limit, offset=offset)
        return self._clone(self._queryset[pagination.slice()], f"paginate:{pagination}")

    def select_related(self, *fields: str) -> Self:
        queryset = self._queryset.select_related(*fields)
        return self._clone(queryset, f"select_related:{','.join(fields)}")

    def prefetch_related(self, *lookups: str | Prefetch) -> Self:
        queryset = self._queryset.prefetch_related(*lookups)
        return self._clone(queryset, f"prefetch_related:{len(lookups)}")

    def annotate(self, **annotations: object) -> Self:
        queryset = self._queryset.annotate(**annotations)
        return self._clone(queryset, f"annotate:{','.join(annotations.keys())}")

    def all(self) -> tuple[ModelT, ...]:
        return tuple(self._queryset)

    def one(self) -> ModelT:
        return self._queryset.get()

    def maybe_one(self) -> ModelT | None:
        return self._queryset.first()

    def count(self) -> int:
        return self._queryset.count()

    def exists(self) -> bool:
        return self._queryset.exists()

    def _clone(self, queryset: QuerySet[ModelT], step: str) -> Self:
        return type(self)(queryset, steps=self._steps + (step,))


def query(queryset: QuerySet[ModelT]) -> QueryChain[ModelT]:
    return QueryChain(queryset)


def _describe_lookup_keys(lookups: dict[str, object], conditions: tuple[Q, ...]) -> str:
    parts = list(lookups.keys())
    if conditions:
        parts.append(f"q:{len(conditions)}")
    return ",".join(parts) if parts else "all"


__all__ = ["QueryChain", "query"]
