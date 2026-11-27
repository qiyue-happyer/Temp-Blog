"""Server-side state for refresh-token rotation and revocation.

Single-administrator deployment: one process keeps the currently valid refresh
``jti`` per user plus a revocation set.  Logout and rotation therefore take
effect immediately (第 11.1 验收：登出后 refresh 重放被拒).

The store lives in memory on purpose - the project must not grow a tenth table,
and a lost map only means "log in again", never "old token still works".
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone

_lock = threading.Lock()
_current: dict[int, str] = {}
_revoked: dict[str, datetime] = {}


def _purge_expired() -> None:
    now = datetime.now(timezone.utc)
    for jti, expiry in list(_revoked.items()):
        if expiry <= now:
            _revoked.pop(jti, None)


def register(user_id: int, jti: str) -> None:
    with _lock:
        old = _current.get(user_id)
        if old:
            _revoked[old] = datetime.now(timezone.utc)
        _current[user_id] = jti
        _purge_expired()


def is_valid(user_id: int, jti: str) -> bool:
    with _lock:
        _purge_expired()
        return _current.get(user_id) == jti and jti not in _revoked


def revoke(user_id: int, jti: str | None = None) -> None:
    with _lock:
        target = jti or _current.get(user_id)
        if target:
            _revoked[target] = datetime.now(timezone.utc)
        _current.pop(user_id, None)


def reset() -> None:  # pragma: no cover - test helper
    with _lock:
        _current.clear()
        _revoked.clear()
