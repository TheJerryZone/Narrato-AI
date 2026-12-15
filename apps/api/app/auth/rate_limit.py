import asyncio
import hashlib
import math
import time
from dataclasses import dataclass
from typing import Protocol

from fastapi import Request
from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    retry_after_s: int


class RateLimiter(Protocol):
    async def check(self, key: str, limit: int, window_s: int) -> RateLimitResult: ...

    async def hit(self, key: str, limit: int, window_s: int) -> RateLimitResult: ...

    async def reset(self, key: str) -> None: ...


class MemoryRateLimiter:
    def __init__(self) -> None:
        self._entries: dict[str, tuple[int, float]] = {}
        self._lock = asyncio.Lock()

    async def hit(self, key: str, limit: int, window_s: int) -> RateLimitResult:
        now = time.monotonic()
        async with self._lock:
            count, expires_at = self._entries.get(key, (0, 0.0))
            if expires_at <= now:
                count, expires_at = 0, now + window_s
            count += 1
            self._entries[key] = (count, expires_at)
            retry_after = max(1, math.ceil(expires_at - now))
            return RateLimitResult(count <= limit, retry_after)

    async def check(self, key: str, limit: int, window_s: int) -> RateLimitResult:
        now = time.monotonic()
        async with self._lock:
            count, expires_at = self._entries.get(key, (0, 0.0))
            if expires_at <= now:
                return RateLimitResult(True, window_s)
            retry_after = max(1, math.ceil(expires_at - now))
            return RateLimitResult(count < limit, retry_after)

    async def reset(self, key: str) -> None:
        async with self._lock:
            self._entries.pop(key, None)


class RedisRateLimiter:
    def __init__(self, redis: Redis) -> None:
        self.redis = redis

    async def hit(self, key: str, limit: int, window_s: int) -> RateLimitResult:
        rate_key = f"narrato:rate:{key}"
        count = await self.redis.incr(rate_key)
        if count == 1:
            await self.redis.expire(rate_key, window_s, nx=True)
        ttl = await self.redis.ttl(rate_key)
        retry_after = max(1, ttl if ttl > 0 else window_s)
        return RateLimitResult(count <= limit, retry_after)

    async def check(self, key: str, limit: int, window_s: int) -> RateLimitResult:
        rate_key = f"narrato:rate:{key}"
        count = int(await self.redis.get(rate_key) or 0)
        ttl = await self.redis.ttl(rate_key)
        retry_after = max(1, ttl if ttl > 0 else window_s)
        return RateLimitResult(count < limit, retry_after)

    async def reset(self, key: str) -> None:
        await self.redis.delete(f"narrato:rate:{key}")


def build_rate_limiter(redis: Redis | None) -> RateLimiter:
    return RedisRateLimiter(redis) if redis is not None else MemoryRateLimiter()


def rate_limit_key(namespace: str, value: str) -> str:
    digest = hashlib.sha256(value.encode()).hexdigest()
    return f"{namespace}:{digest}"


def get_client_ip(request: Request) -> str:
    from ipaddress import ip_address

    forwarded_ip = request.headers.get("X-Narrato-Client-IP", "").strip()
    try:
        if forwarded_ip:
            return str(ip_address(forwarded_ip))
    except ValueError:
        pass
    if request.client is None:
        return "unknown"
    try:
        return str(ip_address(request.client.host))
    except ValueError:
        return "unknown"


def get_client_user_agent(request: Request) -> str | None:
    user_agent = request.headers.get(
        "X-Narrato-Client-User-Agent"
    ) or request.headers.get("User-Agent")
    return user_agent[:512] or None if user_agent else None
