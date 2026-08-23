from __future__ import annotations

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable

from backend_platform.api import DependencyLifecycle, injectable
from backend_platform.realtime.contracts import RealtimeEventEnvelope
from backend_platform.realtime.metrics import RealtimeTransportMetrics

ConnectionSender = Callable[[RealtimeEventEnvelope], Awaitable[None]]


@injectable(lifecycle=DependencyLifecycle.SINGLETON)
class RealtimeSubscriptionRegistry:
    def __init__(self, metrics: RealtimeTransportMetrics) -> None:
        self.metrics = metrics
        self._topic_connections: dict[str, set[str]] = defaultdict(set)
        self._connection_topics: dict[str, set[str]] = defaultdict(set)
        self._connection_senders: dict[str, ConnectionSender] = {}
        self._lock = asyncio.Lock()

    async def register_connection(self, connection_id: str, sender: ConnectionSender) -> None:
        async with self._lock:
            self._connection_senders[connection_id] = sender
        self.metrics.record_connection_registered()

    async def unregister_connection(self, connection_id: str) -> None:
        removed_subscription_count = 0
        async with self._lock:
            topics = tuple(self._connection_topics.pop(connection_id, ()))
            removed_subscription_count = len(topics)
            for topic in topics:
                connections = self._topic_connections.get(topic)
                if connections is None:
                    continue
                connections.discard(connection_id)
                if not connections:
                    self._topic_connections.pop(topic, None)
            self._connection_senders.pop(connection_id, None)
        self.metrics.record_connection_unregistered(
            removed_subscription_count=removed_subscription_count,
        )

    async def subscribe(self, connection_id: str, topic: str) -> None:
        added = False
        async with self._lock:
            topic_connections = self._topic_connections[topic]
            if connection_id not in topic_connections:
                topic_connections.add(connection_id)
                self._connection_topics[connection_id].add(topic)
                added = True
        if added:
            self.metrics.record_subscription_added()

    async def unsubscribe(self, connection_id: str, topic: str) -> None:
        removed = False
        async with self._lock:
            connection_topics = self._connection_topics.get(connection_id, set())
            if topic in connection_topics:
                connection_topics.discard(topic)
                removed = True
            connections = self._topic_connections.get(topic)
            if connections is None:
                if removed:
                    self.metrics.record_subscription_removed()
                return
            connections.discard(connection_id)
            if not connections:
                self._topic_connections.pop(topic, None)
        if removed:
            self.metrics.record_subscription_removed()

    async def publish(self, envelope: RealtimeEventEnvelope) -> None:
        async with self._lock:
            target_connection_ids = tuple(self._topic_connections.get(envelope.topic, ()))
            senders = tuple(
                sender
                for connection_id in target_connection_ids
                if (sender := self._connection_senders.get(connection_id)) is not None
            )
        if not senders:
            return
        self.metrics.record_envelope_delivery(
            event_name=envelope.event,
            delivered_count=len(senders),
        )
        await asyncio.gather(*(sender(envelope) for sender in senders), return_exceptions=True)


__all__ = ["ConnectionSender", "RealtimeSubscriptionRegistry"]
