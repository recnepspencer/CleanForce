from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from backend_platform.contracts import StrictContract


class AuthenticatedIdentityLocator(StrictContract):
    subject: str
    email: str


class ActiveIdentityRecord(StrictContract):
    user_id: UUID
    email: str
    principal_id: UUID | None = None
    actor_user_id: UUID | None = None
    actor_email: str | None = None
    is_impersonating: bool = False
    impersonation_session_id: str | None = None
    auth_strength: str | None = None
    purpose_of_use: str | None = None


@dataclass(frozen=True, slots=True)
class ActiveIdentityProof:
    """Identity resolved from the active authenticated request authority."""

    identity: ActiveIdentityRecord
    issuer_token: object
