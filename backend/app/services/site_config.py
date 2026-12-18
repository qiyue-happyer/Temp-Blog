"""Site settings KV access with a typed, cached facade."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import gate_value
from app.models.site_setting import SiteSetting

DEFAULT_CONFIG: dict[str, Any] = {
    "title": "未命名博客",
    "subtitle": "一个安静的角落",
    "description": "记录生活、技术与其他值得写下来的事。",
    "keywords": "博客,随笔,技术",
    "footer_text": "保留所有权利。",
    "copyright": "",
    "icp": "",
    "author": "站长",
    "avatar": "",
    "favicon": "/favicon.svg",
    "default_og_image": "",
    "social_links": [],
    "nav_links": [
        {"label": "首页", "to": "/"},
        {"label": "归档", "to": "/archive"},
        {"label": "标签", "to": "/tags"},
        {"label": "关于", "to": "/about"},
        {"label": "友链", "to": "/links"},
    ],
    "theme": {"accent": "#0071e3", "radius": "apple"},
    # 首页首屏文案：后台「首页文案」里可随时改，正文换行即换行
    "hero_title": "写代码，也写点\n有意思的东西。",
    "hero_kicker": "",
    "hero_lead": "",
    "hero_cta_primary": "开始阅读",
    "hero_cta_secondary": "关于我",
    "posts_per_page": 8,
    "comments_enabled": True,
    "about_md": "",
    "about_html": "",
}

JSON_KEYS = {"social_links", "nav_links", "theme"}


class SiteConfigService:
    """Thin KV layer. Config is small enough that caching is not worth staleness."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _rows(self) -> dict[str, str]:
        result = await self.session.execute(select(SiteSetting))
        return {row.k: row.v for row in result.scalars()}

    async def get_all(self) -> dict[str, Any]:
        rows = await self._rows()
        merged = dict(DEFAULT_CONFIG)
        for key, raw in rows.items():
            if key not in DEFAULT_CONFIG:
                continue
            if key in JSON_KEYS:
                try:
                    merged[key] = json.loads(raw)
                except ValueError:
                    continue
            elif key == "posts_per_page":
                try:
                    merged[key] = int(raw)
                except ValueError:
                    continue
            elif key == "comments_enabled":
                merged[key] = raw.lower() in {"1", "true", "yes", "on"}
            else:
                merged[key] = raw
        return merged

    async def get(self, key: str, default: Any = None) -> Any:
        data = await self.get_all()
        return data.get(key, default)

    async def set_many(self, values: dict[str, Any]) -> dict[str, Any]:
        for key, value in values.items():
            if key not in DEFAULT_CONFIG:
                continue
            if isinstance(value, (dict, list)):
                raw = json.dumps(value, ensure_ascii=False)
            elif isinstance(value, bool):
                raw = "true" if value else "false"
            else:
                raw = str(value)
            row = await self.session.get(SiteSetting, key)
            if row is None:
                self.session.add(SiteSetting(k=key, v=raw))
            else:
                row.v = raw
        await self.session.commit()
        return await self.get_all()

    async def public_config(self) -> dict[str, Any]:
        data = await self.get_all()
        # The rendered about HTML is served by /site/about, never with the config.
        data.pop("about_md", None)
        data.pop("about_html", None)
        return {
            **data,
            "public": gate_value("site_public"),
            "allow_anonymous_read": gate_value("site_public") and gate_value("allow_anonymous_read"),
            "allow_anonymous_write": gate_value("site_public") and gate_value("allow_anonymous_write"),
        }
