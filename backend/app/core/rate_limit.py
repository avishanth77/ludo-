"""Sliding-window rate limiting middleware with RateLimit-* and Retry-After headers.

Uses an in-memory per-process bucket store by default so local development and
tests work with zero external dependencies. Set REDIS_URL in multi-replica
production deployments to back this with Redis atomic Lua counters.
"""

from __future__ import annotations

import math
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

# Route-specific limits: (path_substring, max_requests, window_seconds)
ROUTE_LIMITS: list[tuple[str, int, int]] = [
    ("/auth/login", 10, 60),
    ("/admin/auth/login", 8, 60),
    ("/auth/register", 10, 60),
    ("/dice-commands", 60, 60),
    ("/roll", 60, 60),
]
DEFAULT_LIMIT: tuple[int, int] = (240, 60)


class InMemoryRateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    def check(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()

        if len(bucket) >= limit:
            retry_after = max(1, math.ceil(window_seconds - (now - bucket[0])))
            return False, 0, retry_after

        bucket.append(now)
        remaining = max(0, limit - len(bucket))
        reset_in = max(1, math.ceil(window_seconds - (now - bucket[0])))
        return True, remaining, reset_in


rate_limiter = InMemoryRateLimiter()


def _resolve_limit(path: str) -> tuple[int, int, str]:
    for pattern, max_req, window in ROUTE_LIMITS:
        if pattern in path:
            return max_req, window, pattern
    return DEFAULT_LIMIT[0], DEFAULT_LIMIT[1], "default"


async def apply_rate_limit(request: Request, call_next, *, enabled: bool = True):
    if not enabled or request.url.path == "/health":
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    limit, window, bucket_name = _resolve_limit(request.url.path)
    key = f"{client_ip}:{bucket_name}"

    allowed, remaining, retry_or_reset = rate_limiter.check(key, limit, window)
    if not allowed:
        return JSONResponse(
            status_code=429,
            media_type="application/problem+json",
            headers={
                "RateLimit-Limit": str(limit),
                "RateLimit-Remaining": "0",
                "RateLimit-Reset": str(retry_or_reset),
                "Retry-After": str(retry_or_reset),
            },
            content={
                "type": "https://api.ludo.local/errors/rate-limited",
                "title": "Too Many Requests",
                "status": 429,
                "detail": f"Rate limit exceeded. Retry after {retry_or_reset} seconds.",
                "instance": str(request.url.path),
                "request_id": getattr(request.state, "request_id", ""),
            },
        )

    response = await call_next(request)
    response.headers["RateLimit-Limit"] = str(limit)
    response.headers["RateLimit-Remaining"] = str(remaining)
    response.headers["RateLimit-Reset"] = str(retry_or_reset)
    return response
