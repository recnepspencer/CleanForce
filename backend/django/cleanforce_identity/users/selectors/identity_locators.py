from __future__ import annotations

from cleanforce_identity.sessions.contracts import AuthenticatedSessionState
from cleanforce_identity.users.contracts import AuthenticatedIdentityLocator


def derive_identity_locator(
    session_state: AuthenticatedSessionState,
) -> AuthenticatedIdentityLocator:
    return AuthenticatedIdentityLocator(
        subject=session_state.claims.sub,
        email=session_state.claims.email,
    )
