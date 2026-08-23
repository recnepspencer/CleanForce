from __future__ import annotations


def relation_lookup(relation: str, field: str) -> str:
    if not relation:
        raise ValueError("relation must be provided.")
    if not field:
        raise ValueError("field must be provided.")
    return f"{relation}__{field}"


def relation_lookups(relation: str, /, **lookups: object) -> dict[str, object]:
    if not relation:
        raise ValueError("relation must be provided.")
    if not lookups:
        return {f"{relation}__isnull": False}
    return {relation_lookup(relation, field): value for field, value in lookups.items()}


__all__ = ["relation_lookup", "relation_lookups"]
