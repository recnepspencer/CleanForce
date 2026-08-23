from __future__ import annotations

from backend_platform.api import controller_action, status_from
from backend_platform.authorization import AccessActionDecision, require_allowed_action

from cleanforce_identity.impersonation.actions import (
    BeginImpersonationSession,
    EndImpersonationSession,
    ReadImpersonationSession,
)
from cleanforce_identity.impersonation.requests import (
    BeginImpersonationRequest,
    EndImpersonationRequest,
    ReadImpersonationSessionRequest,
)
from cleanforce_identity.impersonation.resources import (
    IdentityImpersonationOperationResource,
    IdentityImpersonationSessionResource,
)


class ImpersonationSessionController:
    @staticmethod
    @controller_action()
    def show(
        request: ReadImpersonationSessionRequest,
        decision: AccessActionDecision,
        action: ReadImpersonationSession,
    ) -> IdentityImpersonationSessionResource:
        require_allowed_action(
            decision,
            message="You are not authorized to view impersonation state.",
            code="identity_impersonation_view_denied",
        )
        return status_from(
            action(request.actor, request.request), IdentityImpersonationSessionResource
        )

    @staticmethod
    @controller_action()
    def create(
        request: BeginImpersonationRequest,
        decision: AccessActionDecision,
        action: BeginImpersonationSession,
    ) -> IdentityImpersonationSessionResource:
        require_allowed_action(
            decision,
            message="You are not authorized to start impersonation.",
            code="identity_impersonation_start_denied",
        )
        return status_from(
            action(request.actor, request.request, request.service_input),
            IdentityImpersonationSessionResource,
        )

    @staticmethod
    @controller_action()
    def destroy(
        request: EndImpersonationRequest,
        decision: AccessActionDecision,
        action: EndImpersonationSession,
    ) -> IdentityImpersonationOperationResource:
        require_allowed_action(
            decision,
            message="You are not authorized to end impersonation.",
            code="identity_impersonation_end_denied",
        )
        return status_from(
            action(request.actor, request.request),
            IdentityImpersonationOperationResource,
        )


__all__ = ["ImpersonationSessionController"]
