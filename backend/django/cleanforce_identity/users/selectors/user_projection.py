from __future__ import annotations

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.users.contracts import ActiveIdentityRecord
from cleanforce_identity.users.projections.user import PlatformUserProjection
from cleanforce_identity.users.selectors.identity_records import (
    resolve_active_identity_record,
)
from cleanforce_identity.users.selectors.user_records import (
    PlatformUserRecord,
    read_user_record_by_id,
)


def resolve_authenticated_user_projection(
    session_state: AuthenticatedSessionState,
) -> PlatformUserProjection:
    return resolve_user_projection_for_identity(resolve_active_identity_record(session_state))


def resolve_user_projection_for_identity(
    active_identity: ActiveIdentityRecord,
) -> PlatformUserProjection:
    user = read_user_record_by_id(active_identity.user_id)
    return _project_user_record(user)


def _project_user_record(user: PlatformUserRecord) -> PlatformUserProjection:
    return PlatformUserProjection(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
    )
