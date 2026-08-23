from __future__ import annotations

from uuid import UUID

from django.http import Http404

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.sessions.errors import InvalidAuthenticatedSessionError
from cleanforce_identity.users.contracts import (
    ActiveIdentityRecord,
    AuthenticatedIdentityLocator,
)
from cleanforce_identity.users.errors import InactiveIdentityRecordError
from cleanforce_identity.users.selectors.identity_locators import derive_identity_locator
from cleanforce_identity.users.selectors.user_records import read_user_record_by_id


def read_active_identity(locator: AuthenticatedIdentityLocator) -> ActiveIdentityRecord:
    user = _read_canonical_user(locator)

    if not user.is_active:
        raise InactiveIdentityRecordError()

    return ActiveIdentityRecord(
        user_id=user.id,
        email=user.email,
        principal_id=user.id,
    )


def resolve_active_identity_record(
    session_state: AuthenticatedSessionState,
) -> ActiveIdentityRecord:
    locator = derive_identity_locator(session_state)
    return read_active_identity(locator)


def _read_canonical_user(locator: AuthenticatedIdentityLocator):
    try:
        user_id = UUID(locator.subject)
    except (TypeError, ValueError) as exc:
        raise InvalidAuthenticatedSessionError("Authenticated session subject is invalid") from exc

    try:
        return read_user_record_by_id(user_id)
    except Http404 as exc:
        raise InvalidAuthenticatedSessionError("Authenticated user no longer exists") from exc
