from __future__ import annotations

from backend_platform.contracts import InputContract


class BeginImpersonationContract(InputContract):
    user_id: str
    reason: str
    reauth_challenge_id: str


__all__ = ["BeginImpersonationContract"]
