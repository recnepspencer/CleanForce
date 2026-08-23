from __future__ import annotations

from backend_platform.authorization import (
    AccessActorContext,
    AccessFactKind,
    AccessFactSet,
    AccessResourceEnvelope,
    CollectionScope,
    RelationshipFacts,
    current_authorization_scope_id,
)
from backend_platform.contracts import StrictContract


class IdentityImpersonationAccessTarget(StrictContract):
    action: str
    actor_user_id: str
    authority_scope_id: str
    target_user_id: str | None = None
    target_is_active: bool | None = None
    current_impersonation_active: bool = False


class IdentityImpersonationFacts(AccessFactSet):
    resource_type = IdentityImpersonationAccessTarget
    supported_fact_kinds = (AccessFactKind.RELATIONSHIPS, AccessFactKind.COLLECTION_SCOPE)

    def build_resource_envelope(self, resource: object) -> AccessResourceEnvelope:
        if not isinstance(resource, IdentityImpersonationAccessTarget):
            raise TypeError("Unsupported identity impersonation access resource.")
        return AccessResourceEnvelope(
            app_slug="identity",
            resource_type="identity_impersonation_session",
            resource_id=resource.target_user_id or resource.actor_user_id,
            scope_kind="identity",
            scope_id=resource.authority_scope_id,
            authority_scope_id=resource.authority_scope_id,
            owner_ids=() if resource.target_user_id is None else (resource.target_user_id,),
        )

    def relationships(self, actor: AccessActorContext, resource: object) -> RelationshipFacts:
        if not isinstance(resource, IdentityImpersonationAccessTarget):
            return RelationshipFacts()
        truth_keys: list[str] = []
        truth_keys.append("authenticated_actor")
        if not resource.current_impersonation_active:
            truth_keys.append("impersonation_not_active")
        if resource.current_impersonation_active:
            truth_keys.append("impersonation_active")
        if resource.target_is_active is True:
            truth_keys.append("target_active")
        if (
            resource.target_user_id is not None
            and resource.target_user_id != resource.actor_user_id
        ):
            truth_keys.append("target_not_self")
        return RelationshipFacts(truth_keys=tuple(truth_keys))

    def collection_scope(
        self,
        actor: AccessActorContext,
        resource: object | None = None,
    ) -> CollectionScope:
        return CollectionScope.all()


def default_authority_scope_id() -> str:
    return current_authorization_scope_id()


__all__ = [
    "IdentityImpersonationAccessTarget",
    "IdentityImpersonationFacts",
    "default_authority_scope_id",
]
