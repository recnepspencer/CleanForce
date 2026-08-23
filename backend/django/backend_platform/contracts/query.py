from __future__ import annotations

from pydantic import Field

from backend_platform.contracts.base import InputContract


class QueryContract(InputContract):
    pass


class PaginationQueryContract(QueryContract):
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=50, ge=1, le=200)


class SearchQueryContract(QueryContract):
    query: str | None = None


class IncludeQueryContract(QueryContract):
    include: tuple[str, ...] = ()


class SortQueryContract(QueryContract):
    sort: tuple[str, ...] = ()


class FilterSetQueryContract(QueryContract):
    filters: tuple[str, ...] = ()


class ResourceListQueryContract(
    PaginationQueryContract,
    SearchQueryContract,
    IncludeQueryContract,
    SortQueryContract,
    FilterSetQueryContract,
):
    pass


__all__ = [
    "FilterSetQueryContract",
    "IncludeQueryContract",
    "PaginationQueryContract",
    "QueryContract",
    "ResourceListQueryContract",
    "SearchQueryContract",
    "SortQueryContract",
]
