from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from backend_platform.api.errors import PlatformDeclarationError
from backend_platform.api.provenance import DeclarationSource, capture_declaration_source

if TYPE_CHECKING:
    from backend_platform.realtime.contracts import RealtimeServerSubscribedMessage
    from backend_platform.realtime.controllers import RealtimeControllerActionDescriptor
    from backend_platform.realtime.effects import EffectRoute, RealtimeEffectRegistry
    from backend_platform.realtime.requests import RealtimeSubscriptionRequestContract


@dataclass(frozen=True)
class RealtimeLiveAuthorityDefinition:
    authority_name: str
    topic_prefix: str
    request_type: type[RealtimeSubscriptionRequestContract[Any, Any]]
    subscribe_controller: RealtimeControllerActionDescriptor[Any]
    authority_targets: tuple[str, ...]
    effect_names: tuple[str, ...]
    route_effect: EffectRoute
    declaration_source: DeclarationSource

    def register_effect_routes(self, registry: RealtimeEffectRegistry) -> None:
        for effect_name in self.effect_names:
            registry.register(effect_name, self.route_effect)

    def build_subscription_message(self, *, topic: str) -> RealtimeServerSubscribedMessage:
        from backend_platform.realtime.contracts import RealtimeServerSubscribedMessage

        return RealtimeServerSubscribedMessage(
            topic=topic,
            authority_name=self.authority_name,
            authority_targets=self.authority_targets,
        )

    def __post_init__(self) -> None:
        if not self.authority_name:
            raise PlatformDeclarationError(
                "Realtime live authority declarations require a non-empty authority name.",
                code="realtime_live_authority_missing_name",
            )
        if not self.topic_prefix:
            raise PlatformDeclarationError(
                "Realtime live authority declarations require a non-empty topic prefix.",
                code="realtime_live_authority_missing_topic_prefix",
                detail={"authority_name": self.authority_name},
            )
        if self.request_type.authority_name != self.authority_name:
            raise PlatformDeclarationError(
                "Realtime live authority request contracts must declare the same authority name as the authority definition.",
                code="realtime_live_authority_request_mismatch",
                detail={
                    "authority_name": self.authority_name,
                    "request_type": self.request_type.__name__,
                    "declared_request_authority": self.request_type.authority_name,
                    "source_file": self.declaration_source.file_path,
                    "source_line": self.declaration_source.line_number,
                },
            )
        if self.subscribe_controller.request_type is not self.request_type:
            raise PlatformDeclarationError(
                "Realtime live authority controllers must bind the same request type declared by the authority.",
                code="realtime_live_authority_controller_request_mismatch",
                detail={
                    "authority_name": self.authority_name,
                    "request_type": self.request_type.__name__,
                    "controller_request_type": self.subscribe_controller.request_type.__name__,
                    "source_file": self.declaration_source.file_path,
                    "source_line": self.declaration_source.line_number,
                },
            )
        if not self.authority_targets:
            raise PlatformDeclarationError(
                "Realtime live authority declarations require at least one authority target.",
                code="realtime_live_authority_missing_targets",
                detail={"authority_name": self.authority_name},
            )
        if len(set(self.authority_targets)) != len(self.authority_targets):
            raise PlatformDeclarationError(
                "Realtime live authority declarations must not duplicate authority targets.",
                code="realtime_live_authority_duplicate_targets",
                detail={
                    "authority_name": self.authority_name,
                    "authority_targets": self.authority_targets,
                },
            )
        if not self.effect_names:
            raise PlatformDeclarationError(
                "Realtime live authority declarations require at least one routed effect.",
                code="realtime_live_authority_missing_effects",
                detail={"authority_name": self.authority_name},
            )
        if len(set(self.effect_names)) != len(self.effect_names):
            raise PlatformDeclarationError(
                "Realtime live authority declarations must not duplicate effect registrations.",
                code="realtime_live_authority_duplicate_effects",
                detail={"authority_name": self.authority_name, "effect_names": self.effect_names},
            )


def define_live_authority(
    *,
    authority_name: str,
    topic_prefix: str,
    request_type: type[RealtimeSubscriptionRequestContract[Any, Any]],
    subscribe_controller: RealtimeControllerActionDescriptor[Any],
    authority_targets: Iterable[str] | None = None,
    effect_names: Iterable[str],
    route_effect: EffectRoute,
    source: DeclarationSource | None = None,
) -> RealtimeLiveAuthorityDefinition:
    resolved_targets = tuple(authority_targets or (authority_name,))
    resolved_effect_names = tuple(effect_names)
    declaration_source = source or capture_declaration_source()
    return RealtimeLiveAuthorityDefinition(
        authority_name=authority_name,
        topic_prefix=topic_prefix,
        request_type=request_type,
        subscribe_controller=subscribe_controller,
        authority_targets=resolved_targets,
        effect_names=resolved_effect_names,
        route_effect=route_effect,
        declaration_source=declaration_source,
    )


def register_live_authorities(
    *,
    authorities: Iterable[RealtimeLiveAuthorityDefinition],
    effect_registry: RealtimeEffectRegistry,
) -> tuple[RealtimeLiveAuthorityDefinition, ...]:
    resolved = tuple(authorities)
    for authority in resolved:
        authority.register_effect_routes(effect_registry)
    return resolved


__all__ = [
    "RealtimeLiveAuthorityDefinition",
    "define_live_authority",
    "register_live_authorities",
]
