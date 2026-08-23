from __future__ import annotations

from backend_platform.authorization import (
    AccessPolicy,
    action,
    allow,
    deny,
    predicate,
    resource,
)

from cleanforce_identity.impersonation.access.facts import (
    IdentityImpersonationAccessTarget,
    IdentityImpersonationFacts,
    default_authority_scope_id,
)


def relationship_predicate(relationship_key: str, *, reason_code: str):
    return predicate(
        key=relationship_key,
        reason_codes=(reason_code,),
        evaluator=lambda facts: facts.relationships.has(relationship_key),
    )


class IdentityImpersonationPolicy(AccessPolicy):
    pass


IDENTITY_IMPERSONATE_CAPABILITY = "platform.identity.impersonate"


IdentityImpersonationPolicy.declare_resource(
    resource(app="identity", type="identity_impersonation_session", scope="identity")
)
IdentityImpersonationPolicy.use_facts(IdentityImpersonationFacts)

READ_IMPERSONATION_SESSION_ACTION = action(
    "read_impersonation_session",
    capability=IDENTITY_IMPERSONATE_CAPABILITY,
).rules(
    allow.if_(
        relationship_predicate(
            "authenticated_actor",
            reason_code="identity.impersonation.authenticated_actor",
        )
    ),
    deny.otherwise(),
)

START_IMPERSONATION_ACTION = action(
    "start_impersonation",
    capability=IDENTITY_IMPERSONATE_CAPABILITY,
).rules(
    allow.if_(
        predicate(
            key="start_impersonation_allowed",
            reason_codes=("identity.impersonation.allowed",),
            guard_codes=(
                "impersonation_already_active",
                "impersonation_self_forbidden",
                "impersonation_target_inactive",
            ),
            evaluator=lambda facts: (
                facts.relationships.has("authenticated_actor")
                and facts.relationships.has("impersonation_not_active")
                and facts.relationships.has("target_not_self")
                and facts.relationships.has("target_active")
            ),
        )
    ),
    deny.otherwise(),
)

END_IMPERSONATION_ACTION = action(
    "end_impersonation",
    capability=IDENTITY_IMPERSONATE_CAPABILITY,
).rules(
    allow.if_(
        relationship_predicate(
            "authenticated_actor",
            reason_code="identity.impersonation.authenticated_actor",
        )
    ),
    deny.otherwise(),
)

IdentityImpersonationPolicy.declare_action(READ_IMPERSONATION_SESSION_ACTION)
IdentityImpersonationPolicy.declare_action(START_IMPERSONATION_ACTION)
IdentityImpersonationPolicy.declare_action(END_IMPERSONATION_ACTION)

READ_IMPERSONATION_SESSION_ACTION = IdentityImpersonationPolicy.action_named(
    "read_impersonation_session"
)
START_IMPERSONATION_ACTION = IdentityImpersonationPolicy.action_named("start_impersonation")
END_IMPERSONATION_ACTION = IdentityImpersonationPolicy.action_named("end_impersonation")


def create_read_impersonation_target(actor_user_id: str) -> IdentityImpersonationAccessTarget:
    return IdentityImpersonationAccessTarget(
        action="read",
        actor_user_id=actor_user_id,
        authority_scope_id=default_authority_scope_id(),
    )


def create_start_impersonation_target(
    *,
    actor_user_id: str,
    target_user_id: str,
    target_is_active: bool,
    current_impersonation_active: bool,
) -> IdentityImpersonationAccessTarget:
    return IdentityImpersonationAccessTarget(
        action="start",
        actor_user_id=actor_user_id,
        authority_scope_id=default_authority_scope_id(),
        target_user_id=target_user_id,
        target_is_active=target_is_active,
        current_impersonation_active=current_impersonation_active,
    )


def create_end_impersonation_target(
    *,
    actor_user_id: str,
    current_impersonation_active: bool,
) -> IdentityImpersonationAccessTarget:
    return IdentityImpersonationAccessTarget(
        action="end",
        actor_user_id=actor_user_id,
        authority_scope_id=default_authority_scope_id(),
        current_impersonation_active=current_impersonation_active,
    )


__all__ = [
    "END_IMPERSONATION_ACTION",
    "IdentityImpersonationPolicy",
    "READ_IMPERSONATION_SESSION_ACTION",
    "START_IMPERSONATION_ACTION",
    "create_end_impersonation_target",
    "create_read_impersonation_target",
    "create_start_impersonation_target",
]
