from __future__ import annotations

from backend_platform.api import DependencyLifecycle, injectable
from backend_platform.contracts import StrictContract


class RealtimeTransportSnapshot(StrictContract):
    active_connections: int
    active_topic_subscriptions: int
    connection_accepts: int
    connection_closes: int
    subscribe_attempts: int
    subscribe_denials: int
    unsubscribe_attempts: int
    published_envelopes: int
    delivered_envelopes: int
    external_envelopes_received: int
    external_consumer_restarts: int
    external_consumer_failures: int
    published_event_counts: dict[str, int]
    delivered_event_counts: dict[str, int]


@injectable(lifecycle=DependencyLifecycle.SINGLETON)
class RealtimeTransportMetrics:
    def __init__(self) -> None:
        self._active_connections = 0
        self._active_topic_subscriptions = 0
        self._connection_accepts = 0
        self._connection_closes = 0
        self._subscribe_attempts = 0
        self._subscribe_denials = 0
        self._unsubscribe_attempts = 0
        self._published_envelopes = 0
        self._delivered_envelopes = 0
        self._external_envelopes_received = 0
        self._external_consumer_restarts = 0
        self._external_consumer_failures = 0
        self._published_event_counts: dict[str, int] = {}
        self._delivered_event_counts: dict[str, int] = {}

    def record_connection_registered(self) -> None:
        self._connection_accepts += 1
        self._active_connections += 1

    def record_connection_unregistered(self, *, removed_subscription_count: int) -> None:
        self._connection_closes += 1
        self._active_connections = max(0, self._active_connections - 1)
        self._active_topic_subscriptions = max(
            0,
            self._active_topic_subscriptions - removed_subscription_count,
        )

    def record_subscribe_attempt(self) -> None:
        self._subscribe_attempts += 1

    def record_subscribe_denial(self) -> None:
        self._subscribe_denials += 1

    def record_subscription_added(self) -> None:
        self._active_topic_subscriptions += 1

    def record_unsubscribe_attempt(self) -> None:
        self._unsubscribe_attempts += 1

    def record_subscription_removed(self) -> None:
        self._active_topic_subscriptions = max(0, self._active_topic_subscriptions - 1)

    def record_envelope_published(self, *, event_name: str) -> None:
        self._published_envelopes += 1
        self._published_event_counts[event_name] = (
            self._published_event_counts.get(event_name, 0) + 1
        )

    def record_envelope_delivery(self, *, event_name: str, delivered_count: int) -> None:
        self._delivered_envelopes += delivered_count
        self._delivered_event_counts[event_name] = (
            self._delivered_event_counts.get(event_name, 0) + delivered_count
        )

    def record_external_envelope_received(self) -> None:
        self._external_envelopes_received += 1

    def record_external_consumer_restart(self) -> None:
        self._external_consumer_restarts += 1

    def record_external_consumer_failure(self) -> None:
        self._external_consumer_failures += 1

    def snapshot(self) -> RealtimeTransportSnapshot:
        return RealtimeTransportSnapshot(
            active_connections=self._active_connections,
            active_topic_subscriptions=self._active_topic_subscriptions,
            connection_accepts=self._connection_accepts,
            connection_closes=self._connection_closes,
            subscribe_attempts=self._subscribe_attempts,
            subscribe_denials=self._subscribe_denials,
            unsubscribe_attempts=self._unsubscribe_attempts,
            published_envelopes=self._published_envelopes,
            delivered_envelopes=self._delivered_envelopes,
            external_envelopes_received=self._external_envelopes_received,
            external_consumer_restarts=self._external_consumer_restarts,
            external_consumer_failures=self._external_consumer_failures,
            published_event_counts=dict(self._published_event_counts),
            delivered_event_counts=dict(self._delivered_event_counts),
        )


__all__ = [
    "RealtimeTransportMetrics",
    "RealtimeTransportSnapshot",
]
