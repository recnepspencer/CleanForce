from __future__ import annotations

from backend_platform.requests import ProtectedMutationRequest

from cleanforce_identity.impersonation.access import (
    READ_IMPERSONATION_SESSION_ACTION,
    create_read_impersonation_target,
)
from cleanforce_identity.users.contracts.identity_records import ActiveIdentityRecord
from cleanforce_identity.users.facade import current_actor_identity


class ReadImpersonationSessionRequest(ProtectedMutationRequest[ActiveIdentityRecord, None]):
    identity_resolver = current_actor_identity
    access_action = READ_IMPERSONATION_SESSION_ACTION

    def build_access_resource(self, *, resolved_models: dict[str, object]) -> object:
        return create_read_impersonation_target(actor_user_id=str(self.actor.user_id))


__all__ = ["ReadImpersonationSessionRequest"]
