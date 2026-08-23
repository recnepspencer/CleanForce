from __future__ import annotations

from backend_platform.authorization import (
    AuthorizationCapabilityDecision,
    AuthorizationImpersonationSession,
)
from backend_platform.contracts import ProjectionContract


class IdentityImpersonationSessionProjection(ProjectionContract):
    session: AuthorizationImpersonationSession | None = None
    decision: AuthorizationCapabilityDecision | None = None


class IdentityImpersonationOperationProjection(ProjectionContract):
    status: str
    session: AuthorizationImpersonationSession | None = None
    decision: AuthorizationCapabilityDecision | None = None


__all__ = [
    "IdentityImpersonationOperationProjection",
    "IdentityImpersonationSessionProjection",
]
