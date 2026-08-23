from __future__ import annotations

from django.core.asgi import get_asgi_application

from backend_platform.api.dependencies import dependency_registry
from backend_platform.realtime.broadcaster import RealtimeSubscribablePubSubTransport
from backend_platform.realtime.codec import RealtimeEnvelopeCodec
from backend_platform.realtime.connection import RealtimeConnectionHandler
from backend_platform.realtime.message_handler import RealtimeMessageHandler
from backend_platform.realtime.metrics import RealtimeTransportMetrics
from backend_platform.realtime.registry import realtime_authority_registry
from backend_platform.realtime.runtime import RealtimeExternalPubSubRuntime
from backend_platform.realtime.subscriptions import RealtimeSubscriptionRegistry

REALTIME_PATH = "/api-platform/realtime"


def build_realtime_application():
    django_application = get_asgi_application()
    subscriptions = dependency_registry.resolve(RealtimeSubscriptionRegistry)
    metrics = dependency_registry.resolve(RealtimeTransportMetrics)
    external_runtime = RealtimeExternalPubSubRuntime(
        transport=(
            dependency_registry.resolve(RealtimeSubscribablePubSubTransport)
            if dependency_registry.contains(RealtimeSubscribablePubSubTransport)
            else None
        ),
        codec=dependency_registry.resolve(RealtimeEnvelopeCodec),
        subscriptions=subscriptions,
        metrics=metrics,
    )
    message_handler = RealtimeMessageHandler(subscriptions, realtime_authority_registry, metrics)
    realtime_handler = RealtimeConnectionHandler(subscriptions, message_handler)

    async def application(scope, receive, send):
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                message_type = message.get("type")
                if message_type == "lifespan.startup":
                    await external_runtime.ensure_started()
                    await send({"type": "lifespan.startup.complete"})
                    continue
                if message_type == "lifespan.shutdown":
                    await external_runtime.stop()
                    await send({"type": "lifespan.shutdown.complete"})
                    return
        await external_runtime.ensure_started()
        if scope["type"] == "websocket" and scope.get("path") == REALTIME_PATH:
            await realtime_handler(scope, receive, send)
            return
        await django_application(scope, receive, send)

    return application


__all__ = ["REALTIME_PATH", "build_realtime_application"]
