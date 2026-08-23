from __future__ import annotations

from importlib import import_module

_EXPORTS = {
    "CompositeRealtimeBroadcaster": (
        "backend_platform.realtime.broadcaster",
        "CompositeRealtimeBroadcaster",
    ),
    "EncodedRealtimeBroadcaster": (
        "backend_platform.realtime.broadcaster",
        "EncodedRealtimeBroadcaster",
    ),
    "EncodedRealtimeEnvelope": ("backend_platform.realtime.codec", "EncodedRealtimeEnvelope"),
    "InMemoryRealtimeBroadcaster": (
        "backend_platform.realtime.broadcaster",
        "InMemoryRealtimeBroadcaster",
    ),
    "REALTIME_PATH": ("backend_platform.realtime.asgi", "REALTIME_PATH"),
    "RealtimeBroadcaster": ("backend_platform.realtime.broadcaster", "RealtimeBroadcaster"),
    "RealtimeDomainEffect": ("backend_platform.realtime.effects", "RealtimeDomainEffect"),
    "RealtimeEffectPublisher": ("backend_platform.realtime.effects", "RealtimeEffectPublisher"),
    "RealtimeEnvelopeCodec": ("backend_platform.realtime.codec", "RealtimeEnvelopeCodec"),
    "RealtimeExternalPubSubRuntime": (
        "backend_platform.realtime.runtime",
        "RealtimeExternalPubSubRuntime",
    ),
    "RealtimeIdentityPathRequest": (
        "backend_platform.realtime.requests",
        "RealtimeIdentityPathRequest",
    ),
    "RealtimeLiveAuthorityDefinition": (
        "backend_platform.realtime.live_authority",
        "RealtimeLiveAuthorityDefinition",
    ),
    "RealtimePubSubTransport": ("backend_platform.realtime.broadcaster", "RealtimePubSubTransport"),
    "RealtimeSubscribablePubSubTransport": (
        "backend_platform.realtime.broadcaster",
        "RealtimeSubscribablePubSubTransport",
    ),
    "RealtimeSubscriptionRequestContract": (
        "backend_platform.realtime.requests",
        "RealtimeSubscriptionRequestContract",
    ),
    "RealtimeTransportMetrics": ("backend_platform.realtime.metrics", "RealtimeTransportMetrics"),
    "RealtimeTransportSnapshot": ("backend_platform.realtime.metrics", "RealtimeTransportSnapshot"),
    "build_realtime_application": ("backend_platform.realtime.asgi", "build_realtime_application"),
    "controller_subscription_action": (
        "backend_platform.realtime.controllers",
        "controller_subscription_action",
    ),
    "define_live_authority": ("backend_platform.realtime.live_authority", "define_live_authority"),
    "define_live_authority_endpoint": (
        "backend_platform.realtime.api",
        "define_live_authority_endpoint",
    ),
    "realtime_authority_registry": (
        "backend_platform.realtime.registry",
        "realtime_authority_registry",
    ),
}


def __getattr__(name: str):
    try:
        module_name, attribute_name = _EXPORTS[name]
    except KeyError as exc:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from exc
    module = import_module(module_name)
    return getattr(module, attribute_name)


__all__ = list(_EXPORTS)
