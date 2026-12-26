import asyncio
import json
import logging
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Deque, Dict, List, Optional, Set

from fastapi import WebSocket
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.websocket.replay import fetch_missed_balls, merge_replay_and_buffer

logger = logging.getLogger("krikbuzz.websocket")


@dataclass(eq=False)
class ClientConnection:
    """Tracks a single WebSocket client and its race-safe replay buffer."""

    client_id: str
    websocket: WebSocket
    match_identifier: str
    replaying: bool = True
    highest_sent_seq: int = 0
    buffer: Deque[Dict[str, Any]] = field(default_factory=lambda: deque(maxlen=5000))
    send_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class WebSocketManager:
    """
    Manages native FastAPI WebSocket connections with:
    1. Race-safe PostgreSQL replay + live buffer transition.
    2. Optional Redis Pub/Sub for horizontal multi-instance broadcasting.
    3. Clean in-process fallback when Redis is unavailable.
    """

    def __init__(self) -> None:
        self.instance_id: str = str(uuid.uuid4())
        self._connections: Dict[str, Set[ClientConnection]] = defaultdict(set)
        self._redis: Optional[Redis] = None
        self._pubsub_task: Optional[asyncio.Task] = None
        self._redis_available: bool = False
        self._running: bool = False

    @property
    def redis_available(self) -> bool:
        return self._redis_available

    @property
    def active_connections_count(self) -> int:
        return sum(len(s) for s in self._connections.values())

    def connection_count_for_match(self, match_identifier: str) -> int:
        return len(self._connections.get(match_identifier, set()))

    async def start(self) -> None:
        """Attempt Redis Pub/Sub connection; gracefully degrade to in-process if offline."""
        self._running = True
        if not settings.REDIS_URL:
            logger.info("REDIS_URL not configured; using in-process WebSocket broadcasting.")
            return
        try:
            client = Redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            await client.ping()
            self._redis = client
            self._redis_available = True
            self._pubsub_task = asyncio.create_task(self._redis_listener(), name="ws-redis-pubsub")
            logger.info("Redis Pub/Sub connected (instance=%s)", self.instance_id)
        except Exception as exc:
            logger.warning(
                "Redis unavailable (%s); falling back to in-process WebSocket broadcast.",
                exc,
            )
            self._redis = None
            self._redis_available = False

    async def stop(self) -> None:
        self._running = False
        if self._pubsub_task:
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
            self._pubsub_task = None
        if self._redis:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None
        self._redis_available = False

    async def _redis_listener(self) -> None:
        if not self._redis:
            return
        pubsub = self._redis.pubsub()
        pattern = f"{settings.REDIS_CHANNEL_PREFIX}*"
        try:
            await pubsub.psubscribe(pattern)
            logger.info("Subscribed to Redis pattern: %s", pattern)
            async for message in pubsub.listen():
                if not self._running:
                    break
                if message.get("type") != "pmessage":
                    continue
                raw = message.get("data")
                if not raw:
                    continue
                try:
                    envelope = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                # Skip messages published by this exact instance (already delivered locally for low latency)
                if envelope.get("origin") == self.instance_id:
                    continue
                match_identifier = envelope.get("matchId")
                event = envelope.get("event")
                if match_identifier and isinstance(event, dict):
                    await self._deliver_local(match_identifier, event)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.warning("Redis Pub/Sub listener stopped with error: %s", exc)
            self._redis_available = False
        finally:
            try:
                await pubsub.punsubscribe(pattern)
                await pubsub.aclose()
            except Exception:
                pass

    async def connect_with_replay(
        self,
        websocket: WebSocket,
        session: AsyncSession,
        match_db_id: str,
        match_identifier: str,
        since_seq: int = 0,
    ) -> ClientConnection:
        """
        Accept WebSocket and perform atomic, race-safe replay from PostgreSQL.

        Order of operations:
        1. Accept socket.
        2. Register ClientConnection with replaying=True BEFORE querying DB so any
           live events emitted during the query are captured in client.buffer.
        3. Fetch persisted balls with seq > since_seq in ascending order.
        4. Emit replay batch strictly ascending.
        5. Drain buffer, discarding seq <= highest_sent_seq, and switch to live
           mode synchronously once buffer is empty.
        """
        await websocket.accept()
        client = ClientConnection(
            client_id=str(uuid.uuid4()),
            websocket=websocket,
            match_identifier=match_identifier,
            replaying=True,
            highest_sent_seq=max(0, since_seq),
        )
        # Register BEFORE DB replay read so no concurrent live event can slip past
        self._connections[match_identifier].add(client)

        try:
            # 1. Stream missed persisted balls in chunks so large replays stay bounded
            cursor_seq = max(0, since_seq)
            while True:
                missed = await fetch_missed_balls(
                    session=session,
                    match_db_id=match_db_id,
                    match_identifier=match_identifier,
                    since_seq=cursor_seq,
                    limit=500,
                )
                if not missed:
                    break
                for event in missed:
                    await self._send_to_client(client, event)
                    seq = event.get("seq", cursor_seq)
                    if isinstance(seq, int) and seq > client.highest_sent_seq:
                        client.highest_sent_seq = seq
                        cursor_seq = seq
                if len(missed) < 500:
                    break

            # 2. Drain buffer until empty, then flip replaying=False with zero await in between
            while True:
                if not client.buffer:
                    # Synchronous transition inside single asyncio event loop: no race window
                    client.replaying = False
                    break
                batch: List[Dict[str, Any]] = []
                while client.buffer:
                    batch.append(client.buffer.popleft())
                ordered, new_high = merge_replay_and_buffer(client.highest_sent_seq, batch)
                client.highest_sent_seq = new_high
                for event in ordered:
                    await self._send_to_client(client, event)
        except Exception:
            self.disconnect(client)
            raise

        return client

    def disconnect(self, client: ClientConnection) -> None:
        conns = self._connections.get(client.match_identifier)
        if conns:
            conns.discard(client)
            if not conns:
                self._connections.pop(client.match_identifier, None)

    async def _send_to_client(self, client: ClientConnection, event: Dict[str, Any]) -> bool:
        try:
            async with client.send_lock:
                await client.websocket.send_json(event)
            return True
        except Exception:
            self.disconnect(client)
            return False

    async def _deliver_local(self, match_identifier: str, event: Dict[str, Any]) -> None:
        conns = list(self._connections.get(match_identifier, set()))
        if not conns:
            return

        event_seq = event.get("seq") if event.get("type") == "ball" else None
        tasks = []
        for client in conns:
            if client.replaying:
                # Buffer without yielding; replay loop will merge & deduplicate atomically
                client.buffer.append(event)
                continue
            if isinstance(event_seq, int):
                if event_seq <= client.highest_sent_seq:
                    continue
                client.highest_sent_seq = event_seq
            tasks.append(self._send_to_client(client, event))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def broadcast(self, match_identifier: str, event: Dict[str, Any]) -> None:
        """Broadcast event to local clients immediately and publish to Redis for sibling instances."""
        await self._deliver_local(match_identifier, event)

        if self._redis_available and self._redis is not None:
            channel = f"{settings.REDIS_CHANNEL_PREFIX}{match_identifier}"
            envelope = json.dumps(
                {
                    "origin": self.instance_id,
                    "matchId": match_identifier,
                    "event": event,
                }
            )
            try:
                await self._redis.publish(channel, envelope)
            except Exception as exc:
                logger.warning("Failed to publish event to Redis channel %s: %s", channel, exc)


ws_manager = WebSocketManager()
