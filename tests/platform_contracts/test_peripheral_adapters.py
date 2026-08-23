from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

import pytest
from backend_platform.attachments import AttachmentArtifactOwnerRef
from backend_platform.realtime.codec import RealtimeEnvelopeCodec
from backend_platform.realtime.contracts import RealtimeEventEnvelope

pytestmark = pytest.mark.unit


def test_attachment_owner_accepts_consumer_owned_application_vocabulary() -> None:
    owner = AttachmentArtifactOwnerRef(
        owner_app="documents",
        owner_entity="attachment",
        owner_id=UUID("00000000-0000-0000-0000-000000000001"),
    )

    assert owner.owner_app.value == "documents"
    assert owner.owner_entity.value == "attachment"


def test_realtime_codec_round_trips_without_transport_or_provider_setup() -> None:
    envelope = RealtimeEventEnvelope(
        topic="documents:doc-1",
        event="document.updated",
        entity_id="doc-1",
        sent_at=datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
        payload={"revision": 2},
    )
    codec = RealtimeEnvelopeCodec(channel_name="consumer-events", instance_id="node-a")

    encoded = codec.encode(envelope)

    assert encoded.channel == "consumer-events"
    assert codec.decode(encoded) == envelope
    assert not codec.is_foreign(encoded)
    assert RealtimeEnvelopeCodec(instance_id="node-b").is_foreign(encoded)
