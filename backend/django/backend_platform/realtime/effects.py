from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime

from backend_platform.contracts import StrictContract
from backend_platform.realtime.broadcaster import RealtimeBroadcaster
from backend_platform.realtime.contracts import RealtimeEventEnvelope
from backend_platform.realtime.metrics import RealtimeTransportMetrics


class RealtimeDomainEffect(StrictContract):
    effect_name: str
    entity_id: str
    payload: dict[str, object] | None = None


EffectRoute = Callable[[RealtimeDomainEffect], tuple[RealtimeEventEnvelope, ...]]


class RealtimeEffectRegistry:
    def __init__(self) -> None:
        self._routes_by_effect_name: dict[str, tuple[EffectRoute, ...]] = defaultdict(tuple)

    def clear(self) -> None:
        self._routes_by_effect_name.clear()

    def register(self, effect_name: str, route: EffectRoute) -> None:
        self._routes_by_effect_name[effect_name] = (
            *self._routes_by_effect_name.get(effect_name, ()),
            route,
        )

    def route(self, effect: RealtimeDomainEffect) -> tuple[RealtimeEventEnvelope, ...]:
        routes = self._routes_by_effect_name.get(effect.effect_name, ())
        envelopes: list[RealtimeEventEnvelope] = []
        for route in routes:
            envelopes.extend(route(effect))
        return tuple(envelopes)


class RealtimeEffectPublisher:
    def __init__(
        self,
        broadcaster: RealtimeBroadcaster,
        effects: RealtimeEffectRegistry,
        metrics: RealtimeTransportMetrics,
    ) -> None:
        self.broadcaster = broadcaster
        self.effects = effects
        self.metrics = metrics

    def publish(self, effect: RealtimeDomainEffect) -> None:
        envelopes = self.effects.route(effect)
        for envelope in envelopes:
            self.metrics.record_envelope_published(event_name=envelope.event)
            self.broadcaster.publish(envelope)


def build_realtime_envelope(
    *,
    topic: str,
    event: str,
    entity_id: str,
    payload: dict[str, object] | None = None,
) -> RealtimeEventEnvelope:
    return RealtimeEventEnvelope(
        topic=topic,
        event=event,
        entity_id=entity_id,
        sent_at=datetime.now(UTC),
        payload=payload,
    )


__all__ = [
    "RealtimeDomainEffect",
    "RealtimeEffectPublisher",
    "RealtimeEffectRegistry",
    "build_realtime_envelope",
]
