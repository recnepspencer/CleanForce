from __future__ import annotations

from backend_platform.authorization.policy.capabilities import AccessScopeKind
from backend_platform.contracts import ProjectionContract


class AccessResourceEnvelope(ProjectionContract):
    app_slug: str
    resource_type: str
    resource_id: str
    scope_kind: AccessScopeKind
    scope_id: str
    authority_scope_id: str | None = None
    parent_scope_kind: AccessScopeKind | None = None
    parent_scope_id: str | None = None
    owner_ids: tuple[str, ...] = ()


__all__ = ["AccessResourceEnvelope"]
