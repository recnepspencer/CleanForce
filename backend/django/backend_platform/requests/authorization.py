from __future__ import annotations

from backend_platform.authorization.policy import require_allowed_action, require_visible_result
from backend_platform.requests.contracts import RequestContract


def authorize_request(request: RequestContract) -> RequestContract:
    _evaluate_declared_access(request)
    request.authorize()
    return request


def _evaluate_declared_access(request: RequestContract) -> None:
    action_spec = request.declared_access_action()
    if action_spec is not None:
        decision = request.resolve_access_action_decision(
            policy_spec=action_spec,
            resolved_models={},
        )
        require_allowed_action(decision)
    visibility_spec = request.declared_access_visibility()
    if visibility_spec is not None:
        decision = request.resolve_visibility_decision(
            policy_spec=visibility_spec,
            resolved_models={},
        )
        require_visible_result(decision)


__all__ = ["authorize_request"]
