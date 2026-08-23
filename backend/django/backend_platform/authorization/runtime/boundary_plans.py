from __future__ import annotations

from enum import StrEnum

from backend_platform.authorization.runtime.contracts import AuthorizationDecision
from backend_platform.authorization.runtime.plans import AuthorizationEvaluationPlan
from backend_platform.contracts import ProjectionContract


class AuthorizationArtifactPolicy(StrEnum):
    MINIMAL = "minimal"
    BOUNDARY = "boundary"
    TRACE = "trace"


class AuthorizationBoundaryCheck(ProjectionContract):
    check_key: str
    evaluation_plan: AuthorizationEvaluationPlan


class AuthorizationBoundaryPlan(ProjectionContract):
    checks: tuple[AuthorizationBoundaryCheck, ...] = ()
    artifact_policy: AuthorizationArtifactPolicy = AuthorizationArtifactPolicy.BOUNDARY
    boundary_key: str | None = None
    planner_key: str | None = None
    metadata: dict[str, object] = {}


class AuthorizationBoundaryDecision(ProjectionContract):
    check_key: str
    decision: AuthorizationDecision


class AuthorizationDecisionBundle(ProjectionContract):
    plan: AuthorizationBoundaryPlan
    decisions: tuple[AuthorizationBoundaryDecision, ...] = ()


def decision_for_check_key(
    bundle: AuthorizationDecisionBundle,
    check_key: str,
) -> AuthorizationDecision | None:
    for boundary_decision in bundle.decisions:
        if boundary_decision.check_key == check_key:
            return boundary_decision.decision
    return None


def require_decision_for_check_key(
    bundle: AuthorizationDecisionBundle,
    check_key: str,
) -> AuthorizationDecision:
    decision = decision_for_check_key(bundle, check_key)
    if decision is None:
        raise KeyError(f"Authorization decision missing for check {check_key!r}")
    return decision


__all__ = [
    "AuthorizationArtifactPolicy",
    "AuthorizationBoundaryCheck",
    "AuthorizationBoundaryDecision",
    "AuthorizationBoundaryPlan",
    "AuthorizationDecisionBundle",
    "decision_for_check_key",
    "require_decision_for_check_key",
]
