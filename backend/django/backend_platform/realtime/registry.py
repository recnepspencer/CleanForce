from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from backend_platform.api.errors import PlatformDeclarationError

if TYPE_CHECKING:
    from backend_platform.realtime.live_authority import RealtimeLiveAuthorityDefinition


@dataclass(frozen=True)
class RealtimeAuthorityRegistration:
    authority: RealtimeLiveAuthorityDefinition


class RealtimeAuthorityRegistry:
    def __init__(self) -> None:
        self._authorities_by_prefix: dict[str, RealtimeLiveAuthorityDefinition] = {}
        self._authorities_by_name: dict[str, RealtimeLiveAuthorityDefinition] = {}

    def clear(self) -> None:
        self._authorities_by_prefix.clear()
        self._authorities_by_name.clear()

    def register(self, authority: RealtimeLiveAuthorityDefinition) -> None:
        existing_by_prefix = self._authorities_by_prefix.get(authority.topic_prefix)
        if existing_by_prefix is not None and existing_by_prefix is not authority:
            raise PlatformDeclarationError(
                "Realtime authority registries must not register two authorities with the same topic prefix.",
                code="realtime_registry_duplicate_topic_prefix",
                detail={
                    "topic_prefix": authority.topic_prefix,
                    "existing_authority": existing_by_prefix.authority_name,
                    "new_authority": authority.authority_name,
                },
            )
        existing_by_name = self._authorities_by_name.get(authority.authority_name)
        if existing_by_name is not None and existing_by_name is not authority:
            raise PlatformDeclarationError(
                "Realtime authority registries must not register two authorities with the same authority name.",
                code="realtime_registry_duplicate_authority_name",
                detail={
                    "authority_name": authority.authority_name,
                    "existing_topic_prefix": existing_by_name.topic_prefix,
                    "new_topic_prefix": authority.topic_prefix,
                },
            )
        self._authorities_by_prefix[authority.topic_prefix] = authority
        self._authorities_by_name[authority.authority_name] = authority

    def register_many(self, authorities: Iterable[RealtimeLiveAuthorityDefinition]) -> None:
        for authority in authorities:
            self.register(authority)

    def registered_authorities(self) -> tuple[RealtimeLiveAuthorityDefinition, ...]:
        return tuple(self._authorities_by_name.values())

    def resolve(self, topic: str) -> RealtimeLiveAuthorityDefinition | None:
        for prefix, authority in sorted(
            self._authorities_by_prefix.items(),
            key=lambda item: len(item[0]),
            reverse=True,
        ):
            if topic.startswith(prefix):
                return authority
        return None


realtime_authority_registry = RealtimeAuthorityRegistry()


__all__ = [
    "RealtimeAuthorityRegistration",
    "RealtimeAuthorityRegistry",
    "realtime_authority_registry",
]
