from __future__ import annotations

from datetime import datetime
from typing import Literal

from backend_platform.contracts import InputContract, StrictContract


class RealtimeClientHelloMessage(InputContract):
    type: Literal["hello"] = "hello"


class RealtimeSubscribeMessage(InputContract):
    type: Literal["subscribe"] = "subscribe"
    topic: str


class RealtimeUnsubscribeMessage(InputContract):
    type: Literal["unsubscribe"] = "unsubscribe"
    topic: str


RealtimeClientMessage = (
    RealtimeClientHelloMessage | RealtimeSubscribeMessage | RealtimeUnsubscribeMessage
)


class RealtimeServerReadyMessage(StrictContract):
    type: Literal["ready"] = "ready"
    connection_id: str
    authenticated: bool = True


class RealtimeServerSubscribedMessage(StrictContract):
    type: Literal["subscribed"] = "subscribed"
    topic: str
    authority_name: str
    authority_targets: tuple[str, ...]


class RealtimeServerUnsubscribedMessage(StrictContract):
    type: Literal["unsubscribed"] = "unsubscribed"
    topic: str


class RealtimeServerErrorMessage(StrictContract):
    type: Literal["error"] = "error"
    code: str
    detail: str
    topic: str | None = None


class RealtimeEventEnvelope(StrictContract):
    type: Literal["event"] = "event"
    topic: str
    event: str
    entity_id: str
    sent_at: datetime
    payload: dict[str, object] | None = None


RealtimeServerMessage = (
    RealtimeServerReadyMessage
    | RealtimeServerSubscribedMessage
    | RealtimeServerUnsubscribedMessage
    | RealtimeServerErrorMessage
    | RealtimeEventEnvelope
)


__all__ = [
    "RealtimeClientHelloMessage",
    "RealtimeClientMessage",
    "RealtimeEventEnvelope",
    "RealtimeServerErrorMessage",
    "RealtimeServerMessage",
    "RealtimeServerReadyMessage",
    "RealtimeServerSubscribedMessage",
    "RealtimeServerUnsubscribedMessage",
    "RealtimeSubscribeMessage",
    "RealtimeUnsubscribeMessage",
]
