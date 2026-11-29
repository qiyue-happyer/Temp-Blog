"""Access-gate settings: env defaults with admin-editable DB overrides.

The three gates (SITE_PUBLIC / ALLOW_ANONYMOUS_READ / ALLOW_ANONYMOUS_WRITE)
used to be env-only: changing them required editing .env and restarting.  They
are now stored in ``site_settings`` and applied in memory, so an admin switch
takes effect on the next request.  Environment values remain the fallback for
installations that never touched the switches.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import GATE_KEYS, Settings, apply_gates, gate_source, gate_value, settings
from app.models.site_setting import SiteSetting

_TRUE = {"1", "true", "yes", "on"}


def _as_bool(raw: str) -> bool:
    return raw.strip().lower() in _TRUE


class GateService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def load(self) -> None:
        """Load persisted overrides into memory (called on startup)."""
        result = await self.session.execute(
            select(SiteSetting).where(SiteSetting.k.in_(GATE_KEYS))
        )
        rows = {row.k: _as_bool(row.v) for row in result.scalars()}
        apply_gates(rows)

    async def snapshot(self) -> dict[str, object]:
        """Return the effective value and origin of each gate for the admin UI."""
        result = await self.session.execute(
            select(SiteSetting).where(SiteSetting.k.in_(GATE_KEYS))
        )
        persisted = {row.k: _as_bool(row.v) for row in result.scalars()}
        # Reflect what is actually in the DB even if memory has not been loaded yet.
        apply_gates(persisted)
        return {
            "site_public": gate_value("site_public"),
            "allow_anonymous_read": gate_value("allow_anonymous_read"),
            "allow_anonymous_write": gate_value("allow_anonymous_write"),
            "sources": {key: gate_source(key) for key in GATE_KEYS},
            "env_defaults": {
                key: bool(getattr(settings, key, False)) for key in GATE_KEYS
            },
        }

    async def set(self, key: str, value: bool) -> dict[str, object]:
        if key not in GATE_KEYS:
            raise KeyError(key)
        row = await self.session.get(SiteSetting, key)
        raw = "true" if value else "false"
        if row is None:
            self.session.add(SiteSetting(k=key, v=raw))
        else:
            row.v = raw
        await self.session.commit()
        apply_gates({key: value}, replace=False)
        return await self.snapshot()
