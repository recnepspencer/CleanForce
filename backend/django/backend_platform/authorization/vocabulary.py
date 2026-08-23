"""The closed vocabularies used by authorization decisions.

Nothing in this module imports anything. It is the bottom of the authorization
package precisely so policy declarations and runtime lowering can depend on it
without the compiled platform depending back on either implementation layer.
"""

from __future__ import annotations

from enum import StrEnum


class AuthorizationOutcome(StrEnum):
    ALLOW = "allow"
    ADVISORY = "advisory"
    DENY = "deny"


class PolicyPosture(StrEnum):
    """Which question a plan answers.

    Visibility and action authorization are distinct postures sharing one
    evaluator and one trace model. Keeping them apart at the plan matters
    because an action plan that silently answered a visibility question would
    grant the right to act on the strength of the right to see.
    """

    ACTION = "action"
    VISIBILITY = "visibility"


class AuditCategory(StrEnum):
    """Which record a decision belongs in.

    Part of the capability declaration rather than of the operation: two
    operations invoking one capability owe the same audit category, and letting
    each declare its own is how a governance action ends up filed as
    operational.
    """

    OPERATIONAL = "operational"
    GOVERNANCE = "governance"
    POLICY = "policy"
    PLATFORM = "platform"


class ActingMode(StrEnum):
    SELF = "self"
    IMPERSONATION = "impersonation"
    DELEGATION = "delegation"
    SYSTEM = "system"


# Scope names are deliberately open strings. Applications own the semantic
# vocabulary (for example, which kinds of resource or collection they expose),
# while the platform only compares and carries the selected value.
type AuthorizationScopeKind = str


__all__ = [
    "ActingMode",
    "AuditCategory",
    "AuthorizationOutcome",
    "AuthorizationScopeKind",
    "PolicyPosture",
]
