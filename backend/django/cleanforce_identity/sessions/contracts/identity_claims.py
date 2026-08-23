from __future__ import annotations

from backend_platform.contracts import StrictContract


class ExternalIdentityClaims(StrictContract):
    sub: str
    email: str
    name: str | None = None
    provider_key: str | None = None
    provider_subject: str | None = None
