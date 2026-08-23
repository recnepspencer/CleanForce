"""Fail-closed validation for facts returned by an authorization adapter."""

from __future__ import annotations

from backend_platform.authorization.facts import AuthorizationFacts, ExecutionContext
from backend_platform.authorization.plans import AuthorizationPlanDefinition
from backend_platform.authorization.vocabulary import ActingMode


class AuthorizationFactViolation(PermissionError):
    """Loaded facts contradict the compiled plan or execution context."""


def validate_authorization_facts(
    plan: AuthorizationPlanDefinition,
    facts: AuthorizationFacts,
    context: ExecutionContext,
) -> AuthorizationFacts:
    if facts.context != context:
        raise AuthorizationFactViolation("fact loader replaced the execution context")
    _validate_acting_identity(plan, facts)
    if facts.scope_kind not in plan.scope_kinds:
        raise AuthorizationFactViolation(
            f"scope {facts.scope_kind!r} is outside policy {plan.policy_id!r}"
        )
    if facts.authority_identity_id != context.authority_identity_id:
        raise AuthorizationFactViolation("authority identity does not match the execution context")
    if facts.authority_scope_id != context.authority_scope_id:
        raise AuthorizationFactViolation("authority scope does not match the execution context")
    if not facts.authority_scope_id:
        raise AuthorizationFactViolation("authorization facts require authority scope provenance")
    if not facts.scope_id:
        raise AuthorizationFactViolation("authorization facts require a resource scope")
    if facts.scope_kind == "authority_scope" and facts.scope_id != context.authority_scope_id:
        raise AuthorizationFactViolation(
            "authority-scoped facts do not match the execution context"
        )
    for grant in facts.grants:
        if grant.subject_id is None:
            raise AuthorizationFactViolation(f"grant {grant.grant_id!r} has no subject")
        if (
            grant.authority_identity_id != facts.authority_identity_id
            or grant.authority_scope_id != facts.authority_scope_id
        ):
            raise AuthorizationFactViolation(
                f"grant {grant.grant_id!r} crosses the authorization authority boundary"
            )
    return facts


def _validate_acting_identity(
    plan: AuthorizationPlanDefinition,
    facts: AuthorizationFacts,
) -> None:
    extensions = facts.extensions
    mode = extensions.acting_mode
    if mode is not facts.context.acting_mode:
        raise AuthorizationFactViolation("acting mode does not match the execution context")
    if mode in {ActingMode.SELF, ActingMode.SYSTEM}:
        _validate_direct_identity(facts)
        return
    if mode is ActingMode.IMPERSONATION:
        _validate_impersonation_identity(facts)
        return
    if mode is ActingMode.DELEGATION:
        _validate_delegation_identity(plan, facts)
        return
    raise AuthorizationFactViolation(f"unknown acting mode {mode!r}")


def _validate_direct_identity(facts: AuthorizationFacts) -> None:
    context = facts.context
    extensions = facts.extensions
    mode = extensions.acting_mode
    if len({context.principal_id, context.actor_id, context.effective_subject_id}) != 1:
        raise AuthorizationFactViolation(
            f"{mode.value} authorization requires principal, actor, and subject identity"
        )
    if extensions.impersonation is not None or extensions.delegations:
        raise AuthorizationFactViolation(
            f"{mode.value} authorization cannot carry delegated identity provenance"
        )
    if context.impersonation_session_id is not None:
        raise AuthorizationFactViolation(
            f"{mode.value} authorization cannot carry an impersonation session"
        )


def _validate_impersonation_identity(facts: AuthorizationFacts) -> None:
    context = facts.context
    session = facts.extensions.impersonation
    if session is None or facts.extensions.delegations:
        raise AuthorizationFactViolation(
            "impersonation requires one authority-issued session and no delegation chain"
        )
    actual = (
        session.principal_id,
        session.actor_id,
        session.effective_subject_id,
        session.authority_scope_id,
    )
    expected = (
        context.principal_id,
        context.actor_id,
        context.effective_subject_id,
        context.authority_scope_id,
    )
    if (
        actual != expected
        or context.actor_id == context.effective_subject_id
        or context.impersonation_session_id != session.session_id
    ):
        raise AuthorizationFactViolation(
            "impersonation session does not prove the execution context"
        )


def _validate_delegation_identity(
    plan: AuthorizationPlanDefinition,
    facts: AuthorizationFacts,
) -> None:
    context = facts.context
    chain = facts.extensions.delegations
    if facts.extensions.impersonation is not None or not chain:
        raise AuthorizationFactViolation(
            "delegation requires an authority-issued chain and no impersonation session"
        )
    if context.principal_id != context.actor_id:
        raise AuthorizationFactViolation("delegation principal must be the acting delegate")
    if (
        chain[0].delegator_subject_id != context.effective_subject_id
        or chain[-1].delegate_subject_id != context.actor_id
    ):
        raise AuthorizationFactViolation("delegation chain does not prove the acting identities")
    for previous, current in zip(chain, chain[1:], strict=False):
        if previous.delegate_subject_id != current.delegator_subject_id:
            raise AuthorizationFactViolation("delegation chain is not contiguous")
    for link in chain:
        if (
            not link.active
            or link.authority_scope_id != context.authority_scope_id
            or link.capability_id != plan.capability_id
            or link.scope_kind != facts.scope_kind
            or link.scope_id != facts.scope_id
        ):
            raise AuthorizationFactViolation("delegation provenance is inactive or out of scope")


__all__ = ["AuthorizationFactViolation", "validate_authorization_facts"]
