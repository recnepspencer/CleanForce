from __future__ import annotations

from backend_platform.contracts import StrictContract
from backend_platform.realtime.contracts import RealtimeEventEnvelope


class EncodedRealtimeEnvelope(StrictContract):
    channel: str
    origin_instance_id: str
    payload: str


class RealtimeEnvelopeCodec:
    def __init__(
        self,
        *,
        channel_name: str = "api-platform.realtime",
        instance_id: str = "realtime-instance",
    ) -> None:
        self.channel_name = channel_name
        self.instance_id = instance_id

    def encode(self, envelope: RealtimeEventEnvelope) -> EncodedRealtimeEnvelope:
        return EncodedRealtimeEnvelope(
            channel=self.channel_name,
            origin_instance_id=self.instance_id,
            payload=envelope.model_dump_json(),
        )

    def decode(self, encoded: EncodedRealtimeEnvelope) -> RealtimeEventEnvelope:
        return RealtimeEventEnvelope.model_validate_json(encoded.payload)

    def is_foreign(self, encoded: EncodedRealtimeEnvelope) -> bool:
        return encoded.origin_instance_id != self.instance_id


__all__ = [
    "EncodedRealtimeEnvelope",
    "RealtimeEnvelopeCodec",
]
