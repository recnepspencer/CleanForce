from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol, cast

if TYPE_CHECKING:
    from backend_platform.authorization.policy.policies.specs import (
        AccessPolicyAction,
        AccessPolicyResource,
        AccessPolicyVisibility,
    )
    from backend_platform.requests.contracts import RequestContract


@dataclass(frozen=True)
class AccessResourceLoweringOutcome:
    resource: object | None
    reason: str | None = None

    @property
    def lowered(self) -> bool:
        return self.resource is not None


class AccessResourceLowerer(Protocol):
    def lower_request_resource(
        self,
        *,
        request: RequestContract[object, object, object, object, object],
        policy_spec: AccessPolicyAction | AccessPolicyVisibility,
    ) -> AccessResourceLoweringOutcome: ...

    def classify_request_type(
        self,
        *,
        request_type: type[RequestContract[object, object, object, object, object]],
        policy_spec: AccessPolicyAction | AccessPolicyVisibility,
    ) -> AccessResourceLoweringOutcome: ...


_LOWERERS: dict[str, AccessResourceLowerer] = {}


def register_access_resource_lowerer(*, app_slug: str, lowerer: AccessResourceLowerer) -> None:
    """Register a product/application-owned resource lowering adapter."""

    _LOWERERS[app_slug] = lowerer


def lower_declared_access_resource(
    *,
    request: RequestContract[object, object, object, object, object],
    policy_spec: AccessPolicyAction | AccessPolicyVisibility,
) -> AccessResourceLoweringOutcome:
    resource_spec = _policy_resource_spec(policy_spec)
    if resource_spec is None:
        return AccessResourceLoweringOutcome(
            resource=None,
            reason="Declared access policy does not expose a resource specification.",
        )
    lowerer = _LOWERERS.get(resource_spec.app_slug)
    if lowerer is None:
        return AccessResourceLoweringOutcome(
            resource=None,
            reason=f"No registered access-resource lowerer for app '{resource_spec.app_slug}'.",
        )
    return lowerer.lower_request_resource(request=request, policy_spec=policy_spec)


def classify_declared_access_resource(
    *,
    request_type: type[RequestContract[object, object, object, object, object]],
    policy_spec: AccessPolicyAction | AccessPolicyVisibility,
) -> AccessResourceLoweringOutcome:
    resource_spec = _policy_resource_spec(policy_spec)
    if resource_spec is None:
        return AccessResourceLoweringOutcome(
            resource=None,
            reason="Declared access policy does not expose a resource specification.",
        )
    lowerer = _LOWERERS.get(resource_spec.app_slug)
    if lowerer is None:
        return AccessResourceLoweringOutcome(
            resource=None,
            reason=f"No registered access-resource lowerer for app '{resource_spec.app_slug}'.",
        )
    return lowerer.classify_request_type(request_type=request_type, policy_spec=policy_spec)


def _policy_resource_spec(
    policy_spec: AccessPolicyAction | AccessPolicyVisibility,
) -> AccessPolicyResource | None:
    policy_owner = cast(type[object] | None, getattr(policy_spec, "policy_owner", None))
    if policy_owner is None:
        return None
    return cast("AccessPolicyResource | None", getattr(policy_owner, "resource_spec", None))


__all__ = [
    "AccessResourceLowerer",
    "AccessResourceLoweringOutcome",
    "classify_declared_access_resource",
    "lower_declared_access_resource",
    "register_access_resource_lowerer",
]
