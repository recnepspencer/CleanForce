"""Where a durable invariant is enforced, and by what kind of constraint.

`DurableInvariantDefinition.enforcement` was a free `str`. "database",
"databse" and "we intend to" were all equally acceptable to the compiler, which
left nothing to reject and nothing for a test to check an actual constraint
against.

The locked decision is specific: an invariant expressible as a PostgreSQL
`UNIQUE`, `NOT NULL`, `CHECK`, foreign-key or exclusion constraint *is* enforced
there. So the declaration has to say which of those it is and where it lives,
and declaring `APPLICATION` enforcement for a constraint PostgreSQL can express
is a compilation failure rather than a design choice. Application enforcement of
an expressible invariant is a race condition with a comment on it: two
concurrent transactions both read a clean world and both write.

`table` and `columns` exist so a proof can go and look. Phase 3 established that
an adapter's claim about itself is not evidence; the same applies here, and
`require_durable_invariant_evidence` reads `information_schema` rather than
believing this declaration.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DurableEnforcement(StrEnum):
    DATABASE = "database"
    APPLICATION = "application"


class ConstraintKind(StrEnum):
    UNIQUE = "unique"
    NOT_NULL = "not_null"
    CHECK = "check"
    FOREIGN_KEY = "foreign_key"
    EXCLUSION = "exclusion"


EXPRESSIBLE_IN_POSTGRESQL = frozenset(ConstraintKind)
"""Every constraint kind PostgreSQL can enforce.

Currently the whole enum, which is the point: the enum exists to enumerate what
the substrate can do, so an author cannot name a kind and then claim the
database could not have held it. A kind that PostgreSQL genuinely cannot express
would be added to `ConstraintKind` and left out of this set, and the rule below
would keep working unchanged.
"""


@dataclass(frozen=True, slots=True)
class ConstraintTarget:
    """The PostgreSQL object a durable invariant is enforced by."""

    table: str
    columns: tuple[str, ...]
    kind: ConstraintKind
    definition_sql: str | None = None

    def __post_init__(self) -> None:
        if not self.table:
            raise ValueError("a durable constraint must name its table")
        if not self.columns:
            raise ValueError("a durable constraint must name at least one column")
        if self.kind in {
            ConstraintKind.CHECK,
            ConstraintKind.FOREIGN_KEY,
            ConstraintKind.EXCLUSION,
        } and not (self.definition_sql and self.definition_sql.strip()):
            raise ValueError(
                f"a {self.kind.value} constraint must declare its complete PostgreSQL definition"
            )


__all__ = [
    "EXPRESSIBLE_IN_POSTGRESQL",
    "ConstraintKind",
    "ConstraintTarget",
    "DurableEnforcement",
]
