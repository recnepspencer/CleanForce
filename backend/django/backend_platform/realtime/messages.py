from __future__ import annotations

from backend_platform.realtime.contracts import (
    RealtimeClientHelloMessage,
    RealtimeSubscribeMessage,
    RealtimeUnsubscribeMessage,
)


def parse_realtime_client_message(payload: dict[str, object]):
    message_type = payload.get("type")
    if message_type == "hello":
        return RealtimeClientHelloMessage.model_validate(payload)
    if message_type == "subscribe":
        return RealtimeSubscribeMessage.model_validate(payload)
    if message_type == "unsubscribe":
        return RealtimeUnsubscribeMessage.model_validate(payload)
    raise ValueError("Unsupported realtime message type.")


__all__ = ["parse_realtime_client_message"]
