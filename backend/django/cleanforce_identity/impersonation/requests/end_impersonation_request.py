from __future__ import annotations

from backend_platform.requests import ProtectedMutationRequest

from cleanforce_identity.impersonation.access import (
    END_IMPERSONATION_ACTION,
    create_end_impersonation_target,
)
from cleanforce_identity.impersonation.services import read_active_impersonation_session
from cleanforce_identity.users.contracts.identity_records import ActiveIdentityRecord
from cleanforce_identity.users.facade import current_actor_identity


class EndImpersonationRequest(ProtectedMutationRequest[ActiveIdentityRecord, None]):
    identity_resolver = current_actor_identity
    access_action = END_IMPERSONATION_ACTION

    def build_access_resource(self, *, resolved_models: dict[str, object]) -> object:
        return create_end_impersonation_target(
            actor_user_id=str(self.actor.user_id),
            current_impersonation_active=read_active_impersonation_session(self.request)
            is not None,
        )


__all__ = ["EndImpersonationRequest"]
