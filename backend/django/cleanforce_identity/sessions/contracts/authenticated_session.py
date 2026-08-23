from __future__ import annotations

from backend_platform.contracts import StrictContract

from cleanforce_identity.sessions.contracts.identity_claims import ExternalIdentityClaims


class AuthenticatedSessionState(StrictContract):
    claims: ExternalIdentityClaims
