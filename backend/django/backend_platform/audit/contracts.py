from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import Field

from backend_platform.contracts import StrictContract

type AuditMetadataValue = str | int | float | bool | None


class AuditOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AuditActor(StrictContract):
    user_id: UUID | None = None
    email: str | None = None
    principal_id: UUID | None = None
    effective_user_id: UUID | None = None
    effective_email: str | None = None
    is_impersonating: bool = False


class AuditSubject(StrictContract):
    domain: str
    entity_type: str
    entity_id: str


class AuditEvent(StrictContract):
    event_id: UUID = Field(default_factory=uuid4)
    event_key: str
    occurred_at: datetime
    actor: AuditActor | None = None
    subject: AuditSubject
    outcome: AuditOutcome = AuditOutcome.SUCCEEDED
    metadata: dict[str, AuditMetadataValue] = Field(default_factory=dict)
