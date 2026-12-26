import asyncio
import logging
import uuid
from typing import Optional

from redis.asyncio import Redis

from app.core.config import settings
from app.database.connection import AsyncSessionLocal
from app.simulator.engine import ensure_demo_match, simulate_one_ball

logger = logging.getLogger("krikbuzz.scheduler")

_RENEW_LUA = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("EXPIRE", KEYS[1], tonumber(ARGV[2]))
else
    return 0
end
"""

_RELEASE_LUA = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""


class SimulatorScheduler:
    """
    Background scheduler that drives the always-live `demo` match.

    Uses a Redis distributed lock (SET NX EX + Lua renew/release) so that
    multiple backend instances never simulate the same demo match concurrently.
    When Redis is unavailable, runs cleanly as a single-instance background task.
    """

    def __init__(self) -> None:
        self.owner_id: str = str(uuid.uuid4())
        self.lock_key: str = f"krikbuzz:sim_lock:{settings.DEMO_MATCH_ID}"
        self._task: Optional[asyncio.Task] = None
        self._running: bool = False
        self._redis: Optional[Redis] = None
        self._is_leader: bool = False

    @property
    def is_leader(self) -> bool:
        return self._is_leader

    async def start(self) -> None:
        if not settings.SIMULATOR_ENABLED:
            logger.info("Simulator scheduler disabled via SIMULATOR_ENABLED=false.")
            return

        if settings.REDIS_URL:
            try:
                client = Redis.from_url(
                    settings.REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=2,
                    socket_timeout=2,
                )
                await client.ping()
                self._redis = client
            except Exception as exc:
                logger.warning("Simulator Redis lock unavailable (%s); running single-instance.", exc)
                self._redis = None

        self._running = True
        self._task = asyncio.create_task(self._run_loop(), name="cricket-demo-simulator")
        logger.info(
            "Simulator scheduler started (match=%s, interval=%.1fs, leader_lock=%s)",
            settings.DEMO_MATCH_ID,
            settings.SIMULATOR_INTERVAL_SECONDS,
            "redis" if self._redis else "local",
        )

    async def stop(self) -> None:
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        await self._release_lock()
        if self._redis:
            try:
                await self._redis.aclose()
            except Exception:
                pass
            self._redis = None

    async def _acquire_or_renew_lock(self) -> bool:
        if self._redis is None:
            self._is_leader = True
            return True
        ttl = max(5, int(settings.SIMULATOR_LOCK_TTL_SECONDS))
        try:
            if self._is_leader:
                renewed = await self._redis.eval(_RENEW_LUA, 1, self.lock_key, self.owner_id, ttl)
                if renewed:
                    return True
                self._is_leader = False
            acquired = await self._redis.set(self.lock_key, self.owner_id, nx=True, ex=ttl)
            self._is_leader = bool(acquired)
            return self._is_leader
        except Exception as exc:
            logger.warning("Redis lock check error (%s); proceeding as fallback leader.", exc)
            self._is_leader = True
            return True

    async def _release_lock(self) -> None:
        if self._redis and self._is_leader:
            try:
                await self._redis.eval(_RELEASE_LUA, 1, self.lock_key, self.owner_id)
            except Exception:
                pass
        self._is_leader = False

    async def _run_loop(self) -> None:
        # Ensure demo match exists on startup regardless of leadership
        try:
            async with AsyncSessionLocal() as session:
                await ensure_demo_match(session)
        except Exception as exc:
            logger.exception("Failed to initialize demo match on startup: %s", exc)

        interval = max(1.0, float(settings.SIMULATOR_INTERVAL_SECONDS))
        while self._running:
            loop_start = asyncio.get_running_loop().time()
            try:
                has_lock = await self._acquire_or_renew_lock()
                if has_lock:
                    async with AsyncSessionLocal() as session:
                        await ensure_demo_match(session)
                        await simulate_one_ball(
                            session=session,
                            match_identifier=settings.DEMO_MATCH_ID,
                            broadcast=True,
                            loop_on_complete=True,
                        )
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Error in simulator tick: %s", exc)

            elapsed = asyncio.get_running_loop().time() - loop_start
            sleep_for = max(0.1, interval - elapsed)
            try:
                await asyncio.sleep(sleep_for)
            except asyncio.CancelledError:
                break


simulator_scheduler = SimulatorScheduler()
