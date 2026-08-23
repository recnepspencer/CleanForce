from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cleanforce_identity.users.factories.user_factory import UserFactory

__all__ = ["UserFactory"]


def __getattr__(name: str):
    if name == "UserFactory":
        from cleanforce_identity.users.factories.user_factory import UserFactory

        return UserFactory
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
