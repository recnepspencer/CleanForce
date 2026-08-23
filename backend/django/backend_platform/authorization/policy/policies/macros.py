from __future__ import annotations

from backend_platform.authorization.policy.policies.contracts import (
    AccessPolicyAction,
    AccessPolicyVisibility,
    AccessResolvedSubjectSet,
    AccessResolvedSubjectSetNode,
    AccessSubjectField,
    AccessSubjectRef,
    AccessSubjectSetNodeKind,
)
from backend_platform.authorization.policy.policies.dsl import (
    action,
    allow,
    deny,
    predicate,
    subject_set,
    visibility,
)


def relationship_predicate(
    relationship_key: str,
    *,
    reason_code: str,
):
    return predicate(
        key=relationship_key,
        reason_codes=(reason_code,),
        evaluator=lambda facts: facts.relationships.has(relationship_key),
    )


def authenticated_action(name: str, capability: str) -> AccessPolicyAction:
    return action(name, capability=capability).rules(
        allow.if_(
            relationship_predicate(
                "authenticated_identity",
                reason_code="access.authenticated_identity",
            )
        ),
        deny.otherwise(),
    )


def authenticated_visibility(
    name: str,
    capability: str,
    *,
    scope_key: str = "all",
) -> AccessPolicyVisibility:
    return visibility(name, capability=capability).rules(
        allow.if_(
            relationship_predicate(
                "authenticated_identity",
                reason_code="access.authenticated_identity",
            )
        ).scope(scope_key),
        deny.otherwise(),
    )


class _EffectiveSubjectResolver:
    key = "effective_subject"
    required_fact_kinds = ()

    def resolve(self, facts) -> AccessResolvedSubjectSet:
        return AccessResolvedSubjectSet(
            root=AccessResolvedSubjectSetNode(
                kind=AccessSubjectSetNodeKind.SUBJECT,
                subjects=(
                    AccessSubjectRef(
                        field=AccessSubjectField.EFFECTIVE_SUBJECT_ID,
                        value=facts.resource.resource_id,
                    ),
                ),
            ),
            reason_codes=("access.effective_subject",),
            candidate_grants_considered=("grant.access.self",),
        )


def self_subject():
    return subject_set(_EffectiveSubjectResolver())


def self_action(name: str, capability: str) -> AccessPolicyAction:
    return action(name, capability=capability).rules(
        allow.if_(self_subject()),
        deny.otherwise(),
    )


def self_visibility(
    name: str,
    capability: str,
    *,
    scope_key: str = "self",
) -> AccessPolicyVisibility:
    return visibility(name, capability=capability).rules(
        allow.if_(self_subject()).scope(scope_key),
        deny.otherwise(),
    )


__all__ = [
    "authenticated_action",
    "authenticated_visibility",
    "relationship_predicate",
    "self_action",
    "self_subject",
    "self_visibility",
]
