from __future__ import annotations

from backend_platform.authorization import (
    AuthorizationCapabilityDecision,
    AuthorizationImpersonationSession,
)
from backend_platform.resources import ResourceContract

from cleanforce_identity.impersonation.contracts import (
    IdentityImpersonationSessionProjection,
)


class IdentityImpersonationSessionResource(
    ResourceContract[IdentityImpersonationSessionProjection]
):
    resource_key = "identity.impersonation.session"

    session: AuthorizationImpersonationSession | None = None
    decision: AuthorizationCapabilityDecision | None = None

    @classmethod
    def from_source(
        cls,
        source: IdentityImpersonationSessionProjection,
    ) -> IdentityImpersonationSessionResource:
        return cls.build(
            source,
            session=source.session,
            decision=source.decision,
        )


__all__ = ["IdentityImpersonationSessionResource"]
