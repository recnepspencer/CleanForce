from __future__ import annotations

from uuid import UUID

from django.http import HttpRequest

from cleanforce_identity.sessions.contracts import (
    AuthenticatedSessionState,
    ExternalIdentityClaims,
)
from cleanforce_identity.sessions.errors import (
    IdentityAuthenticationRequiredError,
    InvalidAuthenticatedSessionError,
)
from cleanforce_identity.sessions.session_keys import IDENTITY_CLAIMS_SESSION_KEY


def read_authenticated_session_state(request: HttpRequest) -> AuthenticatedSessionState:
    raw_claims = request.session.get(IDENTITY_CLAIMS_SESSION_KEY)
    if not isinstance(raw_claims, dict):
        raise IdentityAuthenticationRequiredError()

    try:
        claims = ExternalIdentityClaims.model_validate(raw_claims)
    except Exception as exc:
        request.session.flush()
        raise InvalidAuthenticatedSessionError(f"Invalid authenticated session: {exc}") from exc

    try:
        UUID(claims.sub)
    except (TypeError, ValueError) as exc:
        request.session.flush()
        raise InvalidAuthenticatedSessionError("Authenticated session subject is invalid") from exc

    return AuthenticatedSessionState(claims=claims)
