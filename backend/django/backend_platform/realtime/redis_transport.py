from __future__ import annotations

import asyncio
import json

from backend_platform.realtime.broadcaster import RealtimeSubscribablePubSubTransport
from backend_platform.realtime.codec import EncodedRealtimeEnvelope


class RedisRealtimePubSubTransport(RealtimeSubscribablePubSubTransport):
    def __init__(self, *, redis_url: str) -> None:
        from redis import Redis
        from redis.asyncio import Redis as AsyncRedis

        self.redis_url = redis_url
        self._publisher = Redis.from_url(redis_url, decode_responses=True)
        self._subscriber = AsyncRedis.from_url(redis_url, decode_responses=True)

    def publish(self, message: EncodedRealtimeEnvelope) -> None:
        self._publisher.publish(message.channel, message.model_dump_json())

    async def consume_forever(self, *, channel: str, on_message) -> None:
        async with self._subscriber.pubsub() as pubsub:
            await pubsub.subscribe(channel)
            while True:
                raw_message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if raw_message is None:
                    await asyncio.sleep(0.01)
                    continue
                if raw_message.get("type") != "message":
                    continue
                data = raw_message.get("data")
                if not isinstance(data, str):
                    continue
                payload = json.loads(data)
                await on_message(EncodedRealtimeEnvelope.model_validate(payload))

    async def close(self) -> None:
        self._publisher.close()
        self._publisher.connection_pool.disconnect()
        await self._subscriber.aclose()


__all__ = ["RedisRealtimePubSubTransport"]
