from __future__ import annotations


def order_by_fields(
    *fields: str,
    tie_breaker: str | tuple[str, ...] | None = None,
) -> tuple[str, ...]:
    ordering = tuple(field for field in fields if field)
    if tie_breaker is None:
        return ordering
    if isinstance(tie_breaker, str):
        return ordering + (tie_breaker,)
    return ordering + tuple(field for field in tie_breaker if field)


__all__ = ["order_by_fields"]
