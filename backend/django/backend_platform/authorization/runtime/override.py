from __future__ import annotations

from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationDecisionOutcome,
)


def apply_override_decision(
    decision: AuthorizationDecision,
    *,
    override_capability_key: str,
    reason: str,
    evidence: tuple[str, ...] = (),
    is_allowed: bool,
) -> AuthorizationDecision:
    if decision.outcome != AuthorizationDecisionOutcome.ADVISORY:
        return decision

    if decision.trace is None:
        return decision

    trace = decision.trace

    if not is_allowed:
        return AuthorizationDecision(
            capability_key=decision.capability_key,
            outcome=AuthorizationDecisionOutcome.DENY,
            trace=trace.model_copy(
                update={
                    "reason_codes": tuple(trace.reason_codes) + ("override_capability_required",),
                    "override_capability_key": override_capability_key,
                    "override_reason": reason,
                    "override_evidence": evidence,
                }
            ),
        )

    return AuthorizationDecision(
        capability_key=decision.capability_key,
        outcome=AuthorizationDecisionOutcome.ALLOW,
        trace=trace.model_copy(
            update={
                "reason_codes": tuple(trace.reason_codes) + ("override_applied",),
                "override_capability_key": override_capability_key,
                "override_reason": reason,
                "override_evidence": evidence,
            }
        ),
    )
