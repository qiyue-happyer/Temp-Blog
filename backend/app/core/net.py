"""Resolve the real client address used for rate limits, like dedupe and comment logs.

Only the transport peer is trusted. When the app sits behind the local nginx,
uvicorn's ``ProxyHeadersMiddleware`` has already rewritten ``request.client``
from the proxy headers. Reading ``X-Forwarded-For`` by hand is *not* safe:
nginx's ``$proxy_add_x_forwarded_for`` appends the real peer *after* whatever
the client sent, so the left-most entry is attacker-controlled and rotating it
would bypass every per-IP limit.
"""

from __future__ import annotations

from fastapi import Request


def client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


__all__ = ["client_ip"]
