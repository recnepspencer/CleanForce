from __future__ import annotations

import asyncio
from contextlib import suppress

from backend_platform.realtime.broadcaster import RealtimeSubscribablePubSubTransport
from backend_platform.realtime.codec import EncodedRealtimeEnvelope, RealtimeEnvelopeCodec
from backend_platform.realtime.metrics import RealtimeTransportMetrics
from backend_platform.realtime.subscriptions import RealtimeSubscriptionRegistry


class RealtimeExternalPubSubRuntime:
    def __init__(
        self,
        *,
        transport: RealtimeSubscribablePubSubTransport | None,
        codec: RealtimeEnvelopeCodec,
        subscriptions: RealtimeSubscriptionRegistry,
        metrics: RealtimeTransportMetrics,
    ) -> None:
        self.transport = transport
        self.codec = codec
        self.subscriptions = subscriptions
        self.metrics = metrics
        self._task: asyncio.Task[None] | None = None
        self._lock = asyncio.Lock()

    async def ensure_started(self) -> None:
        if self.transport is None:
            return
        created = False
        async with self._lock:
            if self._task is not None and not self._task.done():
                return
            self._task = asyncio.create_task(self._run(), name="realtime-external-pubsub-runtime")
            created = True
        if created:
            await asyncio.sleep(0)

    async def stop(self) -> None:
        async with self._lock:
            task = self._task
            self._task = None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        if self.transport is not None:
            await self.transport.close()

    async def _run(self) -> None:
        first_attempt = True
        while True:
            if not first_attempt:
                self.metrics.record_external_consumer_restart()
            first_attempt = False
            try:
                await self.transport.consume_forever(
                    channel=self.codec.channel_name,
                    on_message=self._handle_encoded_envelope,
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                self.metrics.record_external_consumer_failure()
                await asyncio.sleep(1.0)

    async def _handle_encoded_envelope(self, message: EncodedRealtimeEnvelope) -> None:
        if not self.codec.is_foreign(message):
            return
        envelope = self.codec.decode(message)
        self.metrics.record_external_envelope_received()
        await self.subscriptions.publish(envelope)


__all__ = ["RealtimeExternalPubSubRuntime"]
