"""Consumer-owned permission contract for CleanForce impersonation."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from backend_platform.contracts import StrictContract
from pydantic import model_validator


class ImpersonationAuthorizationRequest(StrictContract):
    actor_user_id: UUID
    target_user_id: UUID
    reason: str
    purpose: str = "identity.impersonation.start"


class ImpersonationAuthorization(StrictContract):
    allowed: bool
    policy_id: str
    evidence: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _require_allow_evidence(self) -> ImpersonationAuthorization:
        if not self.policy_id.strip():
            raise ValueError("impersonation authorization requires a policy id")
        if self.allowed and (not self.evidence or any(not item.strip() for item in self.evidence)):
            raise ValueError("allowed impersonation authorization requires non-empty evidence")
        return self


class ImpersonationAuthorizationAdapter(Protocol):
    def authorize_impersonation(
        self,
        request: ImpersonationAuthorizationRequest,
    ) -> ImpersonationAuthorization: ...


__all__ = [
    "ImpersonationAuthorization",
    "ImpersonationAuthorizationAdapter",
    "ImpersonationAuthorizationRequest",
]
