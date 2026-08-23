from __future__ import annotations

from collections.abc import Iterable

from backend_platform.persistence.contracts import ConcurrencyRevisionSource


class CompositeConcurrencyRevisionSource:
    """Resolve authority revisions from native contribution-owned sources."""

    def __init__(self, sources: Iterable[ConcurrencyRevisionSource]) -> None:
        self._sources = tuple(sources)

    def current_revision(
        self, authority_scope_id: str, coordinate_id: str, key: object
    ) -> int | None:
        revisions = tuple(
            revision
            for source in self._sources
            if (revision := source.current_revision(authority_scope_id, coordinate_id, key))
            is not None
        )
        if len(set(revisions)) > 1:
            raise RuntimeError(f"concurrency revision sources disagree for {coordinate_id}:{key}")
        return revisions[0] if revisions else None

    def semantic_configuration(self) -> tuple[tuple[str, object], ...]:
        return (
            (
                "sources",
                tuple(
                    f"{type(source).__module__}.{type(source).__qualname__}"
                    for source in self._sources
                ),
            ),
        )


__all__ = ["CompositeConcurrencyRevisionSource"]
