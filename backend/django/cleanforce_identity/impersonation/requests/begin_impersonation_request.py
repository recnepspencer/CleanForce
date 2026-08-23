from __future__ import annotations

from uuid import UUID

from backend_platform.api import BadRequestError
from backend_platform.requests import IdentityCollectionCreateRequest, field_rules, required

from cleanforce_identity.impersonation.access import (
    START_IMPERSONATION_ACTION,
    create_start_impersonation_target,
)
from cleanforce_identity.impersonation.contracts import BeginImpersonationContract
from cleanforce_identity.impersonation.services import read_active_impersonation_session
from cleanforce_identity.users.contracts.identity_records import ActiveIdentityRecord
from cleanforce_identity.users.facade import current_actor_identity
from cleanforce_identity.users.selectors.user_records import read_user_record_by_id


class BeginImpersonationRequest(
    IdentityCollectionCreateRequest[
        ActiveIdentityRecord,
        BeginImpersonationContract,
        BeginImpersonationContract,
    ]
):
    payload_contract = BeginImpersonationContract
    identity_resolver = current_actor_identity
    access_action = START_IMPERSONATION_ACTION

    def rules(self):
        return (
            field_rules("user_id", required()),
            field_rules("reason", required()),
            field_rules("reauth_challenge_id", required()),
        )

    def build_access_resource(self, *, resolved_models: dict[str, object]) -> object:
        try:
            target_user_id = UUID(str(self.service_input.user_id).strip())
        except (TypeError, ValueError) as exc:
            raise BadRequestError(
                "Invalid impersonation target id.",
                code="invalid_impersonation_target_id",
            ) from exc
        target = read_user_record_by_id(target_user_id)
        return create_start_impersonation_target(
            actor_user_id=str(self.actor.user_id),
            target_user_id=str(target.id),
            target_is_active=bool(target.is_active),
            current_impersonation_active=read_active_impersonation_session(self.request)
            is not None,
        )

    def normalize(self) -> BeginImpersonationContract:
        return self.data


__all__ = ["BeginImpersonationRequest"]
