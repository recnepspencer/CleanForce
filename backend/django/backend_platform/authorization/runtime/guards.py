from __future__ import annotations

from backend_platform.authorization.runtime.plans import (
    AuthorizationGuardEffect,
    AuthorizationGuardEvaluation,
)
from backend_platform.authorization.runtime.vocabulary import AUTHORIZATION_CAPABILITY_DEFINITIONS

_CAPABILITY_DEFINITION_BY_KEY = {
    definition.key: definition for definition in AUTHORIZATION_CAPABILITY_DEFINITIONS
}


def resolve_capability_guards(
    *,
    capability_key: str,
    guard_context: dict[str, object] | None = None,
) -> tuple[AuthorizationGuardEvaluation, ...]:
    definition = _CAPABILITY_DEFINITION_BY_KEY.get(capability_key)
    if definition is None or not definition.guard_kinds:
        return ()

    guard_kinds = set(definition.guard_kinds)
    guards: list[AuthorizationGuardEvaluation] = []

    if "impersonation_restriction" in guard_kinds:
        current_impersonation_active = bool(
            (guard_context or {}).get("current_impersonation_active")
        )
        self_target = bool((guard_context or {}).get("self_target"))
        target_active = bool((guard_context or {}).get("target_active", True))
        guards.extend(
            (
                AuthorizationGuardEvaluation(
                    code="impersonation_already_active",
                    effect=AuthorizationGuardEffect.HARD_DENY,
                    is_triggered=current_impersonation_active,
                ),
                AuthorizationGuardEvaluation(
                    code="impersonation_self_forbidden",
                    effect=AuthorizationGuardEffect.HARD_DENY,
                    is_triggered=self_target,
                ),
                AuthorizationGuardEvaluation(
                    code="impersonation_target_inactive",
                    effect=AuthorizationGuardEffect.HARD_DENY,
                    is_triggered=not target_active,
                ),
            )
        )

    return tuple(guards)
