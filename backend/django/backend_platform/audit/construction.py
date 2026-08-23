from __future__ import annotations

from datetime import UTC, datetime

from backend_platform.audit.contracts import (
    AuditActor,
    AuditEvent,
    AuditMetadataValue,
    AuditSubject,
)
from backend_platform.authorization.runtime.identity import PlatformIdentityContext


def build_audit_actor(identity: PlatformIdentityContext) -> AuditActor:
    actor_user_id = identity.actor_user_id or identity.user_id
    actor_email = identity.actor_email or identity.email
    return AuditActor(
        user_id=actor_user_id,
        email=actor_email,
        principal_id=identity.principal_id or actor_user_id,
        effective_user_id=identity.user_id,
        effective_email=identity.email,
        is_impersonating=identity.is_impersonating,
    )


def build_audit_event(
    *,
    event_key: str,
    subject: AuditSubject,
    actor: AuditActor | None = None,
    metadata: dict[str, AuditMetadataValue] | None = None,
) -> AuditEvent:
    return AuditEvent(
        event_key=event_key,
        occurred_at=datetime.now(UTC),
        actor=actor,
        subject=subject,
        metadata={} if metadata is None else metadata,
    )
