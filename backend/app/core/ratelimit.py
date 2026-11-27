"""In-process rate limiting (plan §5.1: slowapi, memory backed, single node).

Two independent layers live here:

* :class:`SlidingWindowLimiter` - a tiny dependency-free sliding window used for
  the security-sensitive endpoints (login / comment submission). It is applied
  by hand inside the routes rather than through middleware, so that the client
  key can be derived *after* the body has been parsed.
* ``slowapi`` wired onto the ASGI app as the global backstop for everything else
  (limiter instance is created in :func:`install_rate_limit` and exposed on
  ``request.app.state.limiter``).

Both are intentionally in-memory: the plan explicitly says a single node does
not need Redis. Restarting the process resets the counters, which is acceptable
because the persistent login lockout lives in ``users.locked_until``.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request, status

from app.core.config import settings


def client_key(request: Request, scope: str) -> str:
    """Stable bucket key: real client IP when behind a proxy, else peer IP."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    elif request.client:
        ip = request.client.host
    else:
        ip = "unknown"
    return f"{scope}:{ip}"


class SlidingWindowLimiter:
    """Counts hits per key inside a rolling window.

    Parameters mirror the ``"5/minute"`` setting format so the limits can stay
    in ``.env`` alongside the rest of the configuration.
    """

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _parse(self, rule: str) -> tuple[int, int]:
        amount, _, unit = rule.partition("/")
        window = {
            "second": 1,
            "minute": 60,
            "hour": 3600,
            "day": 86400,
        }.get(unit.strip().lower() or "minute", 60)
        try:
            return max(1, int(amount)), window
        except ValueError:
            return 10, 60

    def hit(self, key: str, rule: str, detail: str) -> None:
        limit, window = self._parse(rule)
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=detail,
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def rate_limit_login(request: Request) -> None:
    limiter.hit(
        client_key(request, "login"),
        settings.login_rate_limit,
        "登录尝试过于频繁，请稍后再试",
    )


def rate_limit_comment(request: Request) -> None:
    limiter.hit(
        client_key(request, "comment"),
        settings.comment_rate_limit,
        "评论提交过于频繁，请稍后再试",
    )


def install_rate_limit(app) -> None:
    """Attach slowapi to the app as a coarse global guard.

    slowapi is optional at import time: if the package is missing the app still
    boots (the hand-rolled limiter above covers login/comments), which keeps the
    development environment forgiving.
    """
    try:
        from slowapi import Limiter, _rate_limit_exceeded_handler
        from slowapi.errors import RateLimitExceeded
        from slowapi.util import get_remote_address
    except ModuleNotFoundError:  # pragma: no cover - dependency is declared
        return

    slow = Limiter(key_func=get_remote_address, default_limits=["600/minute"])
    app.state.limiter = slow
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
