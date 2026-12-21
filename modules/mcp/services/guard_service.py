import json
import time
from typing import Any

from loguru import logger
from redis.asyncio import Redis

from core.config.redis import redis_settings

DEFAULT_IDEMPOTENCY_TTL_SECONDS = 300
DEFAULT_RATE_LIMIT_MAX_CALLS = 60
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = 60


class McpGuardService:
    """Redis-backed idempotency cache and sliding-window rate limiter for MCP calls.

    Fails open with structured warning logs if Redis is temporarily unavailable so
    transient cache outages do not take down task creation.
    """

    def __init__(
        self,
        redis_client: Redis | None = None,
        rate_limit_max_calls: int = DEFAULT_RATE_LIMIT_MAX_CALLS,
        rate_limit_window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
        idempotency_ttl_seconds: int = DEFAULT_IDEMPOTENCY_TTL_SECONDS,
    ) -> None:
        self._redis = redis_client
        self._rate_limit_max_calls = rate_limit_max_calls
        self._rate_limit_window_seconds = rate_limit_window_seconds
        self._idempotency_ttl_seconds = idempotency_ttl_seconds

    def _get_client(self) -> Redis:
        if self._redis is None:
            self._redis = Redis.from_url(redis_settings.url, decode_responses=True)
        return self._redis

    async def check_rate_limit(self, token_id: str) -> bool:
        """Return True if the request is allowed, False if rate-limited."""
        key = f"mcp:ratelimit:{token_id}"
        now = time.time()
        window_start = now - self._rate_limit_window_seconds
        try:
            client = self._get_client()
            pipe = client.pipeline()
            pipe.zremrangebyscore(key, "-inf", window_start)
            pipe.zcard(key)
            pipe.zadd(key, {f"{now:.6f}": now})
            pipe.expire(key, self._rate_limit_window_seconds)
            _, current_count, _, _ = await pipe.execute()
            return int(current_count) < self._rate_limit_max_calls
        except Exception as exc:
            logger.warning(f"[MCP] Redis rate-limit check bypassed due to error: {exc}")
            return True

    async def get_idempotent_result(
        self, user_id: str, idempotency_key: str
    ) -> dict[str, Any] | None:
        """Retrieve a cached tool result for an idempotency key, if present."""
        key = f"mcp:idem:{user_id}:{idempotency_key}"
        try:
            client = self._get_client()
            raw = await client.get(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception as exc:
            logger.warning(f"[MCP] Redis idempotency lookup failed: {exc}")
            return None

    async def store_idempotent_result(
        self, user_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> None:
        """Store a tool result under an idempotency key with TTL."""
        key = f"mcp:idem:{user_id}:{idempotency_key}"
        try:
            client = self._get_client()
            await client.set(
                key,
                json.dumps(payload, default=str),
                ex=self._idempotency_ttl_seconds,
            )
        except Exception as exc:
            logger.warning(f"[MCP] Redis idempotency store failed: {exc}")
