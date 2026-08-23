from __future__ import annotations

from asgiref.sync import sync_to_async

from backend_platform.realtime.auth import RealtimeConnectionContext
from backend_platform.realtime.contracts import (
    RealtimeClientHelloMessage,
    RealtimeServerUnsubscribedMessage,
    RealtimeSubscribeMessage,
    RealtimeUnsubscribeMessage,
)
from backend_platform.realtime.messages import parse_realtime_client_message
from backend_platform.realtime.metrics import RealtimeTransportMetrics
from backend_platform.realtime.registry import RealtimeAuthorityRegistry
from backend_platform.realtime.requests import build_realtime_subscription_request
from backend_platform.realtime.subscriptions import RealtimeSubscriptionRegistry


class RealtimeMessageHandler:
    def __init__(
        self,
        subscriptions: RealtimeSubscriptionRegistry,
        authorities: RealtimeAuthorityRegistry,
        metrics: RealtimeTransportMetrics,
    ) -> None:
        self.subscriptions = subscriptions
        self.authorities = authorities
        self.metrics = metrics

    async def handle(
        self,
        *,
        connection: RealtimeConnectionContext,
        connection_id: str,
        payload: dict[str, object],
    ):
        message = parse_realtime_client_message(payload)
        if isinstance(message, RealtimeClientHelloMessage):
            return None
        if isinstance(message, RealtimeSubscribeMessage):
            self.metrics.record_subscribe_attempt()
            authority = self.authorities.resolve(message.topic)
            if authority is None:
                self.metrics.record_subscribe_denial()
                raise PermissionError(f"Subscription not allowed for topic '{message.topic}'.")
            try:
                subscription_request = build_realtime_subscription_request(
                    authority.request_type,
                    connection,
                    topic=message.topic,
                )
                await sync_to_async(
                    authority.subscribe_controller.invoke,
                    thread_sensitive=True,
                )(subscription_request)
            except Exception:
                self.metrics.record_subscribe_denial()
                raise
            await self.subscriptions.subscribe(connection_id, message.topic)
            return authority.build_subscription_message(topic=message.topic)
        if isinstance(message, RealtimeUnsubscribeMessage):
            self.metrics.record_unsubscribe_attempt()
            await self.subscriptions.unsubscribe(connection_id, message.topic)
            return RealtimeServerUnsubscribedMessage(topic=message.topic)
        return None


__all__ = ["RealtimeMessageHandler"]
