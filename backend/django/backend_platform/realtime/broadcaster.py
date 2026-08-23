from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from asgiref.sync import async_to_sync

from backend_platform.api import DependencyLifecycle, injectable
from backend_platform.realtime.codec import EncodedRealtimeEnvelope, RealtimeEnvelopeCodec
from backend_platform.realtime.contracts import RealtimeEventEnvelope
from backend_platform.realtime.subscriptions import RealtimeSubscriptionRegistry

logger = logging.getLogger(__name__)


class RealtimeBroadcaster:
    def publish(self, envelope: RealtimeEventEnvelope) -> None:
        raise NotImplementedError


class RealtimePubSubTransport:
    def publish(self, message: EncodedRealtimeEnvelope) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        return None


class RealtimeSubscribablePubSubTransport(RealtimePubSubTransport):
    async def consume_forever(
        self,
        *,
        channel: str,
        on_message: Callable[[EncodedRealtimeEnvelope], Awaitable[None]],
    ) -> None:
        raise NotImplementedError


class CompositeRealtimeBroadcaster(RealtimeBroadcaster):
    def __init__(self, broadcasters: tuple[RealtimeBroadcaster, ...]) -> None:
        self.broadcasters = broadcasters

    def publish(self, envelope: RealtimeEventEnvelope) -> None:
        for broadcaster in self.broadcasters:
            try:
                broadcaster.publish(envelope)
            except Exception:
                logger.warning(
                    "Realtime broadcaster failed while publishing %s for %s.",
                    envelope.event,
                    envelope.entity_id,
                    exc_info=True,
                )


@injectable(lifecycle=DependencyLifecycle.SINGLETON)
class InMemoryRealtimeBroadcaster(RealtimeBroadcaster):
    def __init__(self, subscriptions: RealtimeSubscriptionRegistry) -> None:
        self.subscriptions = subscriptions

    def publish(self, envelope: RealtimeEventEnvelope) -> None:
        async_to_sync(self.subscriptions.publish)(envelope)


class EncodedRealtimeBroadcaster(RealtimeBroadcaster):
    def __init__(
        self,
        *,
        transport: RealtimePubSubTransport,
        codec: RealtimeEnvelopeCodec,
    ) -> None:
        self.transport = transport
        self.codec = codec

    def publish(self, envelope: RealtimeEventEnvelope) -> None:
        self.transport.publish(self.codec.encode(envelope))


__all__ = [
    "CompositeRealtimeBroadcaster",
    "EncodedRealtimeBroadcaster",
    "InMemoryRealtimeBroadcaster",
    "RealtimeBroadcaster",
    "RealtimePubSubTransport",
    "RealtimeSubscribablePubSubTransport",
]
