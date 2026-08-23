from __future__ import annotations

from backend_platform.authorization.policy.policies.contracts import AccessPolicy


class AccessPolicyRegistry:
    def __init__(self) -> None:
        self._policies_by_name: dict[str, type[AccessPolicy]] = {}

    def register(self, policy_type: type[AccessPolicy]) -> None:
        from backend_platform.api.errors import PlatformDeclarationError

        key = f"{policy_type.__module__}.{policy_type.__name__}"
        existing = self._policies_by_name.get(key)
        if existing is not None and existing is not policy_type:
            raise PlatformDeclarationError(
                f"Access policy '{key}' is already registered.",
                code="duplicate_access_policy_registration",
                detail={"policy": key},
            )
        self._policies_by_name[key] = policy_type

    def all(self) -> tuple[type[AccessPolicy], ...]:
        return tuple(self._policies_by_name[key] for key in sorted(self._policies_by_name.keys()))

    def clear(self) -> None:
        self._policies_by_name.clear()


access_policy_registry = AccessPolicyRegistry()


__all__ = [
    "AccessPolicyRegistry",
    "access_policy_registry",
]
