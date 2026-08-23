from __future__ import annotations

from backend_platform.application.definitions import (
    ApplicationDefinition,
    DomainDefinition,
    FeatureScope,
)
from backend_platform.compiler.topology_validation import diagnostic, require_unique
from backend_platform.diagnostics import CompilationDiagnostic

ROLLOUT_FEATURE_SCOPES = frozenset(
    {FeatureScope.RUNTIME, FeatureScope.AUTHORITY_SCOPE, FeatureScope.USER}
)


def validate_features(
    domains: tuple[DomainDefinition, ...],
    definition: ApplicationDefinition,
    diagnostics: list[CompilationDiagnostic],
) -> None:
    declarations = tuple(feature for domain in domains for feature in domain.features)
    declared = {feature.feature_id for feature in declarations}
    require_unique("feature", [feature.feature_id for feature in declarations], diagnostics)
    decisions = {item.feature_id: item.enabled for item in definition.deployment.feature_decisions}
    for feature_id in sorted(decisions):
        if feature_id not in declared:
            diagnostics.append(
                diagnostic("feature.unknown", feature_id, "deployment decision has no definition")
            )
    enabled = {
        feature.feature_id
        for feature in declarations
        if decisions.get(feature.feature_id, feature.default_enabled)
    }
    for feature in declarations:
        if feature.feature_id in enabled:
            for dependency in feature.dependencies:
                if dependency not in enabled:
                    diagnostics.append(
                        diagnostic("feature.missing_dependency", feature.feature_id, dependency)
                    )
            for conflict in feature.mutually_exclusive_with:
                if conflict in enabled:
                    diagnostics.append(
                        diagnostic("feature.mutually_exclusive", feature.feature_id, conflict)
                    )
        for reference in feature.dependencies + feature.mutually_exclusive_with:
            if reference not in declared:
                diagnostics.append(
                    diagnostic("feature.unknown_reference", feature.feature_id, reference)
                )
        if feature.scope in ROLLOUT_FEATURE_SCOPES and not feature.removal_gate:
            diagnostics.append(
                diagnostic(
                    "feature.removal_gate_missing",
                    feature.feature_id,
                    "a rollout-scoped feature must declare the gate that retires it",
                )
            )
