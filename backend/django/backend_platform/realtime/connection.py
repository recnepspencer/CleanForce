from __future__ import annotations

import json
import logging
from uuid import uuid4

from asgiref.sync import sync_to_async
from django.db import close_old_connections

from backend_platform.realtime.auth import require_websocket_connection_context
from backend_platform.realtime.contracts import (
    RealtimeEventEnvelope,
    RealtimeServerErrorMessage,
    RealtimeServerReadyMessage,
)
from backend_platform.realtime.message_handler import RealtimeMessageHandler
from backend_platform.realtime.subscriptions import RealtimeSubscriptionRegistry

logger = logging.getLogger(__name__)


class RealtimeConnectionHandler:
    def __init__(
        self,
        subscriptions: RealtimeSubscriptionRegistry,
        messages: RealtimeMessageHandler,
    ) -> None:
        self.subscriptions = subscriptions
        self.messages = messages

    async def __call__(self, scope, receive, send) -> None:
        try:
            # Django reuses DB connections per-thread; a long-lived ASGI
            # worker can end up handing the auth path a connection the
            # backend has already closed (idle timeout, server-side
            # disconnect), surfacing as "InterfaceError: connection
            # already closed". Sweep stale connections before and after
            # the sync auth work so each WebSocket handshake gets a
            # fresh cursor.
            def _auth_with_fresh_db():
                close_old_connections()
                try:
                    return require_websocket_connection_context(scope)
                finally:
                    close_old_connections()

            connection_context = await sync_to_async(
                _auth_with_fresh_db,
                thread_sensitive=True,
            )()
        except Exception as exc:
            logger.warning(
                "Realtime WebSocket auth failed: %s: %s",
                type(exc).__name__,
                exc,
            )
            await send({"type": "websocket.close", "code": 4401})
            return

        await send({"type": "websocket.accept"})
        connection_id = str(uuid4())

        async def send_event(envelope: RealtimeEventEnvelope) -> None:
            await self._send_json(send, envelope.model_dump(mode="json"))

        await self.subscriptions.register_connection(connection_id, send_event)
        await self._send_json(
            send,
            RealtimeServerReadyMessage(connection_id=connection_id).model_dump(mode="json"),
        )

        try:
            while True:
                message = await receive()
                message_type = message.get("type")
                if message_type == "websocket.disconnect":
                    break
                if message_type != "websocket.receive":
                    continue
                text = message.get("text")
                if not isinstance(text, str):
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    await self._send_error(
                        send, code="invalid_json", detail="Message payload must be valid JSON."
                    )
                    continue
                try:
                    response = await self.messages.handle(
                        connection=connection_context,
                        connection_id=connection_id,
                        payload=payload,
                    )
                    if response is not None:
                        await self._send_json(send, response.model_dump(mode="json"))
                except Exception as exc:
                    await self._send_error(send, code="message_error", detail=str(exc))
        finally:
            await self.subscriptions.unregister_connection(connection_id)

    async def _send_error(self, send, *, code: str, detail: str, topic: str | None = None) -> None:
        await self._send_json(
            send,
            RealtimeServerErrorMessage(code=code, detail=detail, topic=topic).model_dump(
                mode="json"
            ),
        )

    async def _send_json(self, send, payload: dict[str, object]) -> None:
        await send({"type": "websocket.send", "text": json.dumps(payload)})


__all__ = ["RealtimeConnectionHandler"]
