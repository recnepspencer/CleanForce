from __future__ import annotations

from django.conf import settings

from backend_platform.authorization.runtime.identity import PlatformIdentityContext
from backend_platform.authorization.runtime.plans import (
    AuthorizationActingMode,
    AuthorizationActorContext,
)


def current_authorization_scope_id() -> str:
    return str(getattr(settings, "AUTHORIZATION_DEFAULT_SCOPE_ID", "global"))


def build_self_actor_context(
    subject_id: str,
    *,
    authority_identity_id: str | None = None,
    authority_scope_id: str | None = None,
    principal_id: str | None = None,
    auth_strength: str | None = None,
    purpose_of_use: str | None = None,
) -> AuthorizationActorContext:
    normalized_authority_identity_id = authority_identity_id or subject_id
    return AuthorizationActorContext(
        principal_id=principal_id or subject_id,
        actor_id=subject_id,
        effective_subject_id=subject_id,
        authority_identity_id=normalized_authority_identity_id,
        authority_scope_id=authority_scope_id or current_authorization_scope_id(),
        acting_mode=AuthorizationActingMode.SELF,
        is_impersonating=False,
        auth_strength=auth_strength,
        purpose_of_use=purpose_of_use,
    )


def build_actor_context_for_identity(
    identity: PlatformIdentityContext,
    *,
    authority_scope_id: str | None = None,
    auth_strength: str | None = None,
    purpose_of_use: str | None = None,
) -> AuthorizationActorContext:
    actor_id = str(identity.actor_user_id or identity.user_id)
    effective_subject_id = str(identity.user_id)
    acting_mode = (
        AuthorizationActingMode.IMPERSONATION
        if identity.is_impersonating
        else AuthorizationActingMode.SELF
    )
    return AuthorizationActorContext(
        principal_id=str(identity.principal_id or identity.actor_user_id or identity.user_id),
        actor_id=actor_id,
        effective_subject_id=effective_subject_id,
        authority_identity_id=effective_subject_id,
        authority_scope_id=authority_scope_id or current_authorization_scope_id(),
        acting_mode=acting_mode,
        is_impersonating=identity.is_impersonating,
        auth_strength=auth_strength or identity.auth_strength,
        purpose_of_use=purpose_of_use or identity.purpose_of_use,
    )
