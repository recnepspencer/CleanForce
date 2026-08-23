from __future__ import annotations

from ninja.errors import HttpError

from backend_platform.authorization.runtime.boundary_plans import (
    AuthorizationDecisionBundle,
    require_decision_for_check_key,
)
from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationDecisionOutcome,
)


def require_allowed_decision(
    decision: AuthorizationDecision,
    *,
    status_code: int = 403,
    message: str = "Authorization required",
    code: str | None = None,
) -> AuthorizationDecision:
    if decision.outcome == AuthorizationDecisionOutcome.ALLOW:
        return decision

    error = HttpError(status_code, message)
    if code is not None:
        error.code = code
    raise error


def require_allowed_bundle_decision(
    bundle: AuthorizationDecisionBundle,
    *,
    check_key: str,
    status_code: int = 403,
    message: str = "Authorization required",
    code: str | None = None,
) -> AuthorizationDecision:
    return require_allowed_decision(
        require_decision_for_check_key(bundle, check_key),
        status_code=status_code,
        message=message,
        code=code,
    )
