from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class QueryPagination:
    limit: int | None = None
    offset: int | None = None

    @classmethod
    def from_page(
        cls,
        *,
        page: int,
        page_size: int,
    ) -> QueryPagination:
        if page < 1:
            raise ValueError("page must be >= 1.")
        if page_size < 1:
            raise ValueError("page_size must be >= 1.")
        return cls(limit=page_size, offset=(page - 1) * page_size)

    def slice(self) -> slice:
        start = self.offset or 0
        stop = None if self.limit is None else start + self.limit
        return slice(start, stop)


__all__ = ["QueryPagination"]
