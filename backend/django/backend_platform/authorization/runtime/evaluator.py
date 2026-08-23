from __future__ import annotations

from backend_platform.authorization.runtime.boundary_plans import (
    AuthorizationArtifactPolicy,
    AuthorizationBoundaryDecision,
    AuthorizationBoundaryPlan,
    AuthorizationDecisionBundle,
)
from backend_platform.authorization.runtime.contracts import (
    AuthorizationDecision,
    AuthorizationDecisionOutcome,
    AuthorizationDecisionTrace,
)
from backend_platform.authorization.runtime.plans import (
    AuthorizationEvaluationPlan,
    AuthorizationEvaluationRequest,
    AuthorizationGuardEffect,
    AuthorizationPlanResolver,
)


def authorize(
    request: AuthorizationEvaluationRequest,
    *,
    resolve: AuthorizationPlanResolver,
) -> AuthorizationDecision:
    return evaluate_authorization_plan(resolve(request))


def evaluate_authorization_boundary_plan(
    plan: AuthorizationBoundaryPlan,
) -> AuthorizationDecisionBundle:
    return AuthorizationDecisionBundle(
        plan=plan,
        decisions=tuple(
            AuthorizationBoundaryDecision(
                check_key=check.check_key,
                decision=_render_decision_for_artifact_policy(
                    evaluate_authorization_plan(check.evaluation_plan),
                    artifact_policy=plan.artifact_policy,
                ),
            )
            for check in plan.checks
        ),
    )


def evaluate_authorization_plan(plan: AuthorizationEvaluationPlan) -> AuthorizationDecision:
    triggered_guards = tuple(guard for guard in plan.guards if guard.is_triggered)
    matched_grants = tuple(
        grant
        for grant in plan.matched_grants
        if grant.capability_key == plan.request.capability_key
        and grant.scope_kind == plan.request.resource.scope_kind
        and grant.scope_id == plan.request.resource.scope_id
    )

    if not matched_grants:
        return _build_decision(
            plan,
            outcome=AuthorizationDecisionOutcome.DENY,
            reason_codes=("no_candidate_grant",),
            grants=matched_grants,
            guards=triggered_guards,
        )

    hard_deny_codes = tuple(
        guard.code
        for guard in triggered_guards
        if guard.effect
        in {AuthorizationGuardEffect.HARD_DENY, AuthorizationGuardEffect.APPLICABILITY}
    )
    if hard_deny_codes:
        return _build_decision(
            plan,
            outcome=AuthorizationDecisionOutcome.DENY,
            reason_codes=_ordered_unique(_allow_reason_codes(matched_grants) + hard_deny_codes),
            grants=matched_grants,
            guards=triggered_guards,
        )

    advisory_codes = tuple(
        guard.code
        for guard in triggered_guards
        if guard.effect
        in {AuthorizationGuardEffect.ADVISORY, AuthorizationGuardEffect.OVERRIDE_ELIGIBLE}
    )
    if advisory_codes:
        return _build_decision(
            plan,
            outcome=AuthorizationDecisionOutcome.ADVISORY,
            reason_codes=_ordered_unique(_allow_reason_codes(matched_grants) + advisory_codes),
            grants=matched_grants,
            guards=triggered_guards,
        )

    return _build_decision(
        plan,
        outcome=AuthorizationDecisionOutcome.ALLOW,
        reason_codes=_allow_reason_codes(matched_grants),
        grants=matched_grants,
        guards=triggered_guards,
    )


def _build_decision(
    plan: AuthorizationEvaluationPlan,
    *,
    outcome: AuthorizationDecisionOutcome,
    reason_codes: tuple[str, ...],
    grants: tuple,
    guards: tuple,
) -> AuthorizationDecision:
    decisive_grant = grants[0] if grants else None
    decisive_grant_label = _grant_label(decisive_grant) if decisive_grant is not None else None
    decisive_guard = guards[0] if guards else None
    return AuthorizationDecision(
        capability_key=plan.request.capability_key,
        outcome=outcome,
        trace=AuthorizationDecisionTrace(
            capability_key=plan.request.capability_key,
            principal_id=plan.request.actor.principal_id,
            actor_id=plan.request.actor.actor_id,
            effective_subject_id=plan.request.actor.effective_subject_id,
            authority_identity_id=plan.request.actor.authority_identity_id,
            authority_scope_id=plan.request.actor.authority_scope_id,
            scope_kind=plan.request.resource.scope_kind,
            scope_id=plan.request.resource.scope_id,
            assignment_ids_considered=tuple(
                assignment_id for grant in grants for assignment_id in grant.origin_assignment_ids
            ),
            candidate_grants_considered=tuple(grant.grant_id for grant in grants),
            candidate_grant_labels_considered=tuple(_grant_label(grant) for grant in grants),
            guard_codes_applied=tuple(guard.code for guard in guards),
            reason_codes=reason_codes,
            decisive_pathway=(
                "no_candidate_grant"
                if not grants
                else f"guard:{decisive_guard.code}"
                if decisive_guard is not None
                else f"grant:{decisive_grant.grant_id}"
            ),
            matched_policy_rule=(
                "policy.rule.no_candidate_grant"
                if not grants
                else f"policy.guard.{decisive_guard.code}"
                if decisive_guard is not None
                else _matched_policy_rule(decisive_grant)
            ),
            grant_origin=decisive_grant.origin_kinds[0]
            if decisive_grant and decisive_grant.origin_kinds
            else None,
            decisive_grant_label=decisive_grant_label,
            policy_version=plan.policy_version,
        ),
    )


def _allow_reason_codes(grants: tuple) -> tuple[str, ...]:
    reason_codes: list[str] = []
    for grant in grants:
        for origin_kind in grant.origin_kinds:
            code = f"grant_origin.{origin_kind}"
            if code not in reason_codes:
                reason_codes.append(code)
    if "grant_matched" not in reason_codes:
        reason_codes.append("grant_matched")
    return tuple(reason_codes)


def _grant_label(grant: object | None) -> str:
    if grant is None:
        return ""
    label = getattr(grant, "grant_label", None)
    if isinstance(label, str) and label.strip():
        return label
    origin_kinds = tuple(getattr(grant, "origin_kinds", ()))
    if origin_kinds:
        return origin_kinds[0].replace("_", " ")
    return str(getattr(grant, "grant_id", "grant"))


def _matched_policy_rule(grant: object | None) -> str | None:
    if grant is None:
        return None
    origin_kinds = tuple(getattr(grant, "origin_kinds", ()))
    if origin_kinds:
        return f"policy.rule.{origin_kinds[0]}"
    return "policy.rule.grant_matched"


def _ordered_unique(values: tuple[str, ...]) -> tuple[str, ...]:
    ordered: list[str] = []
    for value in values:
        if value not in ordered:
            ordered.append(value)
    return tuple(ordered)


def _render_decision_for_artifact_policy(
    decision: AuthorizationDecision,
    *,
    artifact_policy: AuthorizationArtifactPolicy,
) -> AuthorizationDecision:
    trace = decision.trace
    if artifact_policy == AuthorizationArtifactPolicy.MINIMAL:
        return decision.model_copy(update={"trace": None})
    if trace is None or artifact_policy == AuthorizationArtifactPolicy.TRACE:
        return decision
    compact_trace = trace.model_copy(
        update={
            "assignment_ids_considered": (),
            "candidate_grants_considered": (),
            "override_evidence": (),
            "detail_level": "compact",
        }
    )
    return decision.model_copy(update={"trace": compact_trace})
