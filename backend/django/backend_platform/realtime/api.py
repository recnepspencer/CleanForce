from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from backend_platform.api.provenance import DeclarationSource, capture_declaration_source
from backend_platform.realtime.live_authority import (
    RealtimeLiveAuthorityDefinition,
    define_live_authority,
)

if TYPE_CHECKING:
    from backend_platform.realtime.controllers import RealtimeControllerActionDescriptor
    from backend_platform.realtime.effects import EffectRoute
    from backend_platform.realtime.requests import RealtimeSubscriptionRequestContract


def define_live_authority_endpoint(
    *,
    name: str,
    topic_prefix: str,
    request: type[RealtimeSubscriptionRequestContract[object, object]],
    controller: RealtimeControllerActionDescriptor[object],
    authority_targets: Iterable[str] | None = None,
    effects: Iterable[str],
    route_effect: EffectRoute,
    source: DeclarationSource | None = None,
) -> RealtimeLiveAuthorityDefinition:
    declaration_source = source or capture_declaration_source()
    return define_live_authority(
        authority_name=name,
        topic_prefix=topic_prefix,
        request_type=request,
        subscribe_controller=controller,
        authority_targets=authority_targets,
        effect_names=effects,
        route_effect=route_effect,
        source=declaration_source,
    )


__all__ = ["define_live_authority_endpoint"]
