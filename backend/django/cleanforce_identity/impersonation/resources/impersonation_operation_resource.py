from __future__ import annotations

from backend_platform.authorization import (
    AuthorizationCapabilityDecision,
    AuthorizationImpersonationSession,
)
from backend_platform.resources import ResourceContract

from cleanforce_identity.impersonation.contracts import (
    IdentityImpersonationOperationProjection,
)


class IdentityImpersonationOperationResource(
    ResourceContract[IdentityImpersonationOperationProjection]
):
    resource_key = "identity.impersonation.operation"

    status: str
    session: AuthorizationImpersonationSession | None = None
    decision: AuthorizationCapabilityDecision | None = None

    @classmethod
    def from_source(
        cls,
        source: IdentityImpersonationOperationProjection,
    ) -> IdentityImpersonationOperationResource:
        return cls.build(
            source,
            status=source.status,
            session=source.session,
            decision=source.decision,
        )


__all__ = ["IdentityImpersonationOperationResource"]
