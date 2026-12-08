"""Archives (JSON, under /api/v1) + feed/sitemap/robots (XML, at site root)."""

from __future__ import annotations

from datetime import datetime, UTC
# escape() is used to *emit* XML (escaping untrusted text into output),
# never to parse untrusted XML — Bandit cannot tell the two apart.
from xml.sax.saxutils import escape  # nosec B406

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, Response
from sqlalchemy import select

from app.core.config import settings
from app.core.deps import DbSession, OptionalUser, ReadAccess, require_read_access
from app.models.tag import Tag
from app.schemas import ArchiveGroup
from app.services import post_service as svc
from app.services.site_config import SiteConfigService

# /api/v1/archives
router = APIRouter(tags=["archives"])

# /rss.xml, /atom.xml, /sitemap.xml, /robots.txt
public_router = APIRouter(tags=["feed"])


def _base_url(request: Request) -> str:
    return settings.site_url.rstrip("/") or str(request.base_url).rstrip("/")


def _rfc822(dt: datetime | None) -> str:
    value = dt or datetime.now()
    return value.strftime("%a, %d %b %Y %H:%M:%S +0800")


def _iso(dt: datetime | None) -> str:
    value = dt or datetime.now()
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


@router.get("/archives", response_model=list[ArchiveGroup], summary="按年月归档")
async def archives(db: DbSession, _: ReadAccess) -> list[ArchiveGroup]:
    """Every published post grouped by year/month, for the archive page.

    Public since 2026-12-07: the archive is the natural "what has been written
    here" view for a reader who just found the site, and hiding it made the
    blog feel like it had nothing in it.  It still only lists *published*
    posts, so drafts stay invisible.
    """
    posts, _total = await svc.list_posts(db, page=1, size=1000)
    buckets: dict[int, dict[int, list[dict]]] = {}
    for post in posts:
        stamp = post.published_at or post.created_at
        buckets.setdefault(stamp.year, {}).setdefault(stamp.month, []).append(
            {
                "id": post.id,
                "slug": post.slug,
                "title": post.title,
                "published_at": stamp.isoformat(),
            }
        )

    result: list[ArchiveGroup] = []
    for year in sorted(buckets, reverse=True):
        months = [
            {"month": month, "count": len(items), "posts": items}
            for month, items in sorted(buckets[year].items(), reverse=True)
        ]
        result.append(ArchiveGroup(year=year, months=months))
    return result


@public_router.get("/rss.xml", summary="RSS 2.0")
async def rss(request: Request, db: DbSession, user: OptionalUser) -> Response:
    await require_read_access(user)
    posts, _ = await svc.list_posts(db, page=1, size=20)
    config = await SiteConfigService(db).public_config()
    base = _base_url(request)

    items = []
    for post in posts:
        link = f"{base}/posts/{post.slug}"
        stamp = post.published_at or post.created_at
        items.append(
            "    <item>\n"
            f"      <title>{escape(post.title)}</title>\n"
            f"      <link>{escape(link)}</link>\n"
            f'      <guid isPermaLink="true">{escape(link)}</guid>\n'
            f"      <pubDate>{_rfc822(stamp)}</pubDate>\n"
            f"      <description>{escape(post.summary or '')}</description>\n"
            "    </item>"
        )

    newest = (posts[0].published_at or posts[0].created_at) if posts else None
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{escape(config['title'])}</title>\n"
        f"    <link>{escape(base)}</link>\n"
        f"    <description>{escape(config['description'])}</description>\n"
        "    <language>zh-CN</language>\n"
        f"    <lastBuildDate>{_rfc822(newest)}</lastBuildDate>\n"
        f'    <atom:link href="{escape(base)}/rss.xml" rel="self" type="application/rss+xml"/>\n'
        + ("\n".join(items) + "\n" if items else "")
        + "  </channel>\n"
        "</rss>\n"
    )
    return Response(content=xml, media_type="application/rss+xml; charset=utf-8")


@public_router.get("/atom.xml", summary="Atom 1.0")
async def atom(request: Request, db: DbSession, user: OptionalUser) -> Response:
    await require_read_access(user)
    posts, _ = await svc.list_posts(db, page=1, size=20)
    config = await SiteConfigService(db).public_config()
    base = _base_url(request)
    updated = _iso((posts[0].published_at or posts[0].created_at) if posts else None)

    entries = []
    for post in posts:
        link = f"{base}/posts/{post.slug}"
        stamp = post.published_at or post.created_at
        entries.append(
            "  <entry>\n"
            f"    <title>{escape(post.title)}</title>\n"
            f'    <link href="{escape(link)}"/>\n'
            f"    <id>{escape(link)}</id>\n"
            f"    <updated>{_iso(stamp)}</updated>\n"
            f"    <summary>{escape(post.summary or '')}</summary>\n"
            "  </entry>"
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<feed xmlns="http://www.w3.org/2005/Atom">\n'
        f"  <title>{escape(config['title'])}</title>\n"
        f'  <link href="{escape(base)}"/>\n'
        f'  <link href="{escape(base)}/atom.xml" rel="self"/>\n'
        f"  <id>{escape(base)}/</id>\n"
        f"  <updated>{updated}</updated>\n"
        f"  <author><name>{escape(config['author'])}</name></author>\n"
        + ("\n".join(entries) + "\n" if entries else "")
        + "</feed>\n"
    )
    return Response(content=xml, media_type="application/atom+xml; charset=utf-8")


@public_router.get("/sitemap.xml", summary="Sitemap")
async def sitemap(request: Request, db: DbSession, user: OptionalUser) -> Response:
    await require_read_access(user)
    posts, _ = await svc.list_posts(db, page=1, size=500)
    base = _base_url(request)

    body = [
        f"  <url><loc>{escape(base + path)}</loc></url>"
        # 归档 2026-12-07 起对读者公开，所以它也该在 sitemap 里——
        # 这是一份「收录这个站该收录什么」的清单，不是导航菜单。
        for path in ("/", "/archive", "/tags", "/about", "/links")
    ]
    for post in posts:
        stamp = (post.updated_at or post.created_at).strftime("%Y-%m-%d")
        body.append(
            "  <url>"
            f"<loc>{escape(base)}/posts/{escape(post.slug)}</loc>"
            f"<lastmod>{stamp}</lastmod>"
            "</url>"
        )
    tags = list((await db.execute(select(Tag))).scalars())
    for tag in tags:
        body.append(f"  <url><loc>{escape(base)}/tags/{escape(tag.slug)}</loc></url>")

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(body)
        + "\n</urlset>\n"
    )
    return Response(content=xml, media_type="application/xml; charset=utf-8")


@public_router.get("/robots.txt", summary="Robots", response_class=PlainTextResponse)
async def robots() -> PlainTextResponse:
    if not settings.anonymous_read_allowed:
        return PlainTextResponse("User-agent: *\nDisallow: /\n", media_type="text/plain; charset=utf-8")
    base = settings.site_url.rstrip("/")
    return PlainTextResponse(
        f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
        media_type="text/plain; charset=utf-8",
    )
