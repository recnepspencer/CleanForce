"""Lowering a declared authorization plan into a compiled one.

Three of these rules are new in this phase, and they exist because the
declarations they check did not previously exist anywhere the compiler could
see them.

`scope_empty` refuses a policy that does not say what it is defined over.
`semantic_action_missing` refuses a capability declared without the action it
names, which is the field an audit record is read by. `capability_conflict`
refuses two plans that declare one capability differently — now that the
capability declaration lives on the plan, two plans disagreeing about its scopes
or audit category is a divided declaration, and picking one would make the
answer depend on domain ordering.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from backend_platform.application.definitions import AdapterBinding
from backend_platform.authorization.facts import AuthorizationFactLoader
from backend_platform.authorization.plans import (
    AuthorizationPlanDefinition,
    CompiledAuthorizationPlan,
)
from backend_platform.diagnostics import CompilationDiagnostic


@dataclass(frozen=True, slots=True)
class AuthorizationCompilationRequest:
    operation_id: str
    owner_domain: str
    authorization_id: str


def compile_authorization_plan(
    request: AuthorizationCompilationRequest,
    plans: tuple[AuthorizationPlanDefinition, ...],
    bindings: tuple[AdapterBinding, ...],
) -> tuple[CompiledAuthorizationPlan | None, tuple[CompilationDiagnostic, ...]]:
    matching_plans = tuple(item for item in plans if item.policy_id == request.authorization_id)
    if len(matching_plans) != 1:
        return None, (
            _diagnostic(
                "authorization.plan_missing"
                if not matching_plans
                else "authorization.plan_ambiguous",
                request.operation_id,
                f"expected one plan {request.authorization_id!r}; found {len(matching_plans)}",
            ),
        )
    plan = matching_plans[0]
    if plan.owner_domain != request.owner_domain:
        return None, (
            _diagnostic("authorization.owner_mismatch", request.operation_id, plan.policy_id),
        )
    declaration_diagnostics = _declaration_diagnostics(request, plan, plans)
    if declaration_diagnostics:
        return None, declaration_diagnostics
    loader, loader_diagnostics = _fact_loader(request, plan, bindings)
    if loader is None:
        return None, loader_diagnostics
    return CompiledAuthorizationPlan(plan, loader), ()


def _declaration_diagnostics(
    request: AuthorizationCompilationRequest,
    plan: AuthorizationPlanDefinition,
    plans: tuple[AuthorizationPlanDefinition, ...],
) -> tuple[CompilationDiagnostic, ...]:
    """Check the capability and scope declarations the plan now carries."""

    if not plan.scope_kinds:
        return (
            _diagnostic(
                "authorization.scope_empty",
                request.operation_id,
                "an authorization plan must declare the scopes it is defined over",
            ),
        )
    if not plan.semantic_action:
        return (
            _diagnostic(
                "authorization.semantic_action_missing",
                request.operation_id,
                f"capability {plan.capability_id!r} must declare the action it names",
            ),
        )
    conflicting = tuple(
        sorted(
            other.policy_id
            for other in plans
            if other.capability_id == plan.capability_id
            and other.policy_id != plan.policy_id
            and other.capability_declaration() != plan.capability_declaration()
        )
    )
    if conflicting:
        return (
            _diagnostic(
                "authorization.capability_conflict",
                request.operation_id,
                f"{plan.capability_id!r} is declared differently by {', '.join(conflicting)}",
            ),
        )
    return ()


def _fact_loader(
    request: AuthorizationCompilationRequest,
    plan: AuthorizationPlanDefinition,
    bindings: tuple[AdapterBinding, ...],
) -> tuple[AuthorizationFactLoader | None, tuple[CompilationDiagnostic, ...]]:
    """Bind the loading half, and refuse one that can also write.

    A fact loader that writes an authority could change the world it is about
    to be judged against, which is the one thing the load/evaluate split exists
    to prevent.
    """

    matching = tuple(item for item in bindings if item.contract is plan.fact_loader_contract)
    if len(matching) != 1:
        return None, (
            _diagnostic(
                "authorization.fact_loader_missing"
                if not matching
                else "authorization.fact_loader_ambiguous",
                request.operation_id,
                plan.fact_loader_contract.__qualname__,
            ),
        )
    binding = matching[0]
    if binding.writes_authorities:
        return None, (
            _diagnostic(
                "authorization.fact_loader_write_forbidden",
                request.operation_id,
                "authorization fact loaders must be read-only",
            ),
        )
    return cast(AuthorizationFactLoader, binding.provider), ()


def _diagnostic(code: str, operation_id: str, message: str) -> CompilationDiagnostic:
    return CompilationDiagnostic(code, f"operations.{operation_id}.authorization", message)


__all__ = ["AuthorizationCompilationRequest", "compile_authorization_plan"]
