from __future__ import annotations

from backend_platform.api.errors import ForbiddenError, PreconditionFailedError
from backend_platform.authorization.policy.decisions import (
    AccessActionDecision,
    AccessDecisionOutcome,
    VisibilityDecision,
)


def require_allowed_action(
    decision: AccessActionDecision,
    *,
    message: str = "Access denied.",
    code: str = "access_denied",
) -> AccessActionDecision:
    if decision.outcome == AccessDecisionOutcome.ALLOW:
        return decision
    if decision.outcome == AccessDecisionOutcome.ADVISORY:
        raise PreconditionFailedError(
            message,
            code=f"{code}_advisory",
            detail=decision.trace.model_dump() if decision.trace is not None else message,
        )
    raise ForbiddenError(
        message,
        code=code,
        detail=decision.trace.model_dump() if decision.trace is not None else message,
    )


def require_visible_result(
    decision: VisibilityDecision,
    *,
    message: str = "Visibility denied.",
    code: str = "visibility_denied",
) -> VisibilityDecision:
    if decision.outcome == AccessDecisionOutcome.ALLOW:
        return decision
    if decision.outcome == AccessDecisionOutcome.ADVISORY:
        raise PreconditionFailedError(
            message,
            code=f"{code}_advisory",
            detail=decision.trace.model_dump() if decision.trace is not None else message,
        )
    raise ForbiddenError(
        message,
        code=code,
        detail=decision.trace.model_dump() if decision.trace is not None else message,
    )


__all__ = [
    "require_allowed_action",
    "require_visible_result",
]
