from __future__ import annotations

from backend_platform.api import injectable
from backend_platform.audit import (
    AuditSubject,
    build_audit_actor,
    build_audit_event,
    record_audit_event,
)
from django.http import HttpRequest

from cleanforce_identity.impersonation.contracts import (
    BeginImpersonationContract,
    IdentityImpersonationOperationProjection,
    IdentityImpersonationSessionProjection,
)
from cleanforce_identity.impersonation.services import (
    BeginImpersonationSessionService,
    EndImpersonationSessionService,
    ReadImpersonationSessionService,
)
from cleanforce_identity.users.contracts.identity_records import ActiveIdentityRecord


@injectable
class ReadImpersonationSession:
    def __init__(self, service: ReadImpersonationSessionService) -> None:
        self.service = service

    def __call__(
        self,
        identity: ActiveIdentityRecord,
        request: HttpRequest,
    ) -> IdentityImpersonationSessionProjection:
        return self.service(request)


@injectable
class BeginImpersonationSession:
    def __init__(self, service: BeginImpersonationSessionService) -> None:
        self.service = service

    def __call__(
        self,
        identity: ActiveIdentityRecord,
        request: HttpRequest,
        data: BeginImpersonationContract,
    ) -> IdentityImpersonationSessionProjection:
        projection = self.service(request, data)
        if projection.session is not None:
            record_audit_event(
                build_audit_event(
                    event_key="identity.impersonation.started",
                    actor=build_audit_actor(identity),
                    subject=AuditSubject(
                        domain="identity",
                        entity_type="impersonation_session",
                        entity_id=projection.session.session_id,
                    ),
                    metadata={
                        "effective_subject_id": projection.session.effective_subject_id,
                        "actor_id": projection.session.actor_id,
                        "principal_id": projection.session.principal_id,
                        "reason": projection.session.reason,
                    },
                )
            )
        return projection


@injectable
class EndImpersonationSession:
    def __init__(self, service: EndImpersonationSessionService) -> None:
        self.service = service

    def __call__(
        self,
        identity: ActiveIdentityRecord,
        request: HttpRequest,
    ) -> IdentityImpersonationOperationProjection:
        projection = self.service(request)
        if projection.session is not None:
            record_audit_event(
                build_audit_event(
                    event_key="identity.impersonation.ended",
                    actor=build_audit_actor(identity),
                    subject=AuditSubject(
                        domain="identity",
                        entity_type="impersonation_session",
                        entity_id=projection.session.session_id,
                    ),
                    metadata={
                        "effective_subject_id": projection.session.effective_subject_id,
                        "actor_id": projection.session.actor_id,
                        "principal_id": projection.session.principal_id,
                        "status": projection.status,
                    },
                )
            )
        return projection


__all__ = [
    "BeginImpersonationSession",
    "EndImpersonationSession",
    "ReadImpersonationSession",
]
