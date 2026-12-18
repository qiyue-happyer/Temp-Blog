"""Site router - config / about / friend links (8 endpoints)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import and_, func, select, text

from app.core.deps import CurrentUser, DbSession, OptionalUser, ReadAccess
from app.models.friend_link import FriendLink
from app.models.post import Post
from app.models.tag import PostTag, Tag
from app.schemas import (
    AboutOut,
    AboutUpdate,
    FriendLinkIn,
    FriendLinkOut,
    GateOut,
    GateUpdate,
    MonthCountOut,
    SiteConfigOut,
    SiteConfigUpdate,
    SiteOverviewOut,
    TagCountOut,
)
from app.services.gate import GateService
from app.services.markdown import render_markdown
from app.services.site_config import SiteConfigService

router = APIRouter(prefix="/site", tags=["site"])
admin_router = APIRouter(prefix="/admin/gates", tags=["gates"])

_GATE_KEYS = ("site_public", "allow_anonymous_read", "allow_anonymous_write")

ABOUT_KEY = "about_md"
ABOUT_HTML_KEY = "about_html"


@router.get("/config", response_model=SiteConfigOut, summary="站点配置（公开）")
async def get_config(db: DbSession) -> SiteConfigOut:
    data = await SiteConfigService(db).public_config()
    return SiteConfigOut(**data)


@router.put("/config", response_model=SiteConfigOut, summary="更新站点配置")
async def update_config(payload: SiteConfigUpdate, user: CurrentUser, db: DbSession) -> SiteConfigOut:
    service = SiteConfigService(db)
    await service.set_many(payload.model_dump(exclude_none=True))
    return SiteConfigOut(**await service.public_config())


@router.get("/overview", response_model=SiteOverviewOut, summary="站点公开汇总（首页用）")
async def get_overview(db: DbSession, _: ReadAccess) -> SiteOverviewOut:
    """Everything the home page needs for its info bar and side rail.

    One endpoint rather than four: these numbers are only meaningful together
    (posts / tags / reads / likes over the same live-post set), and a single
    round trip keeps the hero from popping in four separate stages.
    """
    live = and_(Post.status == "published", Post.deleted_at.is_(None))

    totals = (
        await db.execute(
            select(
                func.count(Post.id),
                func.coalesce(func.sum(Post.view_count), 0),
                func.coalesce(func.sum(Post.like_count), 0),
                func.coalesce(func.sum(Post.word_count), 0),
                func.min(func.coalesce(Post.published_at, Post.created_at)),
                func.max(func.coalesce(Post.published_at, Post.created_at)),
            ).where(live)
        )
    ).one()
    post_count, views, likes, words, first_at, last_at = totals

    tag_rows = (
        await db.execute(
            select(
                Tag.id,
                Tag.name,
                Tag.slug,
                func.count(PostTag.post_id).label("post_count"),
            )
            .join(PostTag, PostTag.tag_id == Tag.id)
            .join(Post, Post.id == PostTag.post_id)
            .where(live)
            .group_by(Tag.id, Tag.name, Tag.slug)
            .order_by(func.count(PostTag.post_id).desc(), Tag.name)
        )
    ).all()

    stamp = func.coalesce(Post.published_at, Post.created_at)
    month_rows = (
        await db.execute(
            select(
                func.year(stamp).label("y"),
                func.month(stamp).label("m"),
                func.count(Post.id).label("c"),
            )
            .where(live)
            .group_by("y", "m")
            .order_by(text("y DESC"), text("m DESC"))
        )
    ).all()

    return SiteOverviewOut(
        post_count=int(post_count or 0),
        tag_count=len(tag_rows),
        total_views=int(views or 0),
        total_likes=int(likes or 0),
        total_words=int(words or 0),
        first_published=first_at.date() if first_at else None,
        latest_published=last_at.date() if last_at else None,
        tags=[
            TagCountOut(id=row.id, name=row.name, slug=row.slug, post_count=int(row.post_count))
            for row in tag_rows
        ],
        months=[
            MonthCountOut(year=int(row.y), month=int(row.m), count=int(row.c))
            for row in month_rows
        ],
    )


@router.get("/about", response_model=AboutOut, summary="关于页内容")
async def get_about(db: DbSession, _: ReadAccess) -> AboutOut:
    service = SiteConfigService(db)
    raw = await service.get(ABOUT_KEY, "")
    html, _ = render_markdown(raw) if raw else ("", [])
    return AboutOut(content_md=raw or "", content_html=html, updated_at=None)


@router.put("/about", response_model=AboutOut, summary="更新关于页")
async def update_about(payload: AboutUpdate, user: CurrentUser, db: DbSession) -> AboutOut:
    html, _ = render_markdown(payload.content_md)
    await SiteConfigService(db).set_many({ABOUT_KEY: payload.content_md, ABOUT_HTML_KEY: html})
    return AboutOut(content_md=payload.content_md, content_html=html, updated_at=datetime.now())


@router.get("/links", response_model=list[FriendLinkOut], summary="友链列表")
async def list_links(
    db: DbSession, user: OptionalUser, _: ReadAccess, include_hidden: bool = False
) -> list[FriendLinkOut]:
    # 「包含隐藏项」只对登录的管理员生效：匿名请求带 include_hidden=true 也要被忽略。
    if include_hidden and user is None:
        include_hidden = False
    stmt = select(FriendLink).order_by(FriendLink.sort_weight.desc(), FriendLink.id.asc())
    if not include_hidden:
        stmt = stmt.where(FriendLink.is_visible.is_(True))
    rows = list((await db.execute(stmt)).scalars())
    return [FriendLinkOut.model_validate(r) for r in rows]


@router.post("/links", response_model=FriendLinkOut, status_code=status.HTTP_201_CREATED, summary="新增友链")
async def create_link(payload: FriendLinkIn, user: CurrentUser, db: DbSession) -> FriendLinkOut:
    link = FriendLink(**payload.model_dump())
    db.add(link)
    await db.commit()
    await db.refresh(link)
    return FriendLinkOut.model_validate(link)


@router.put("/links/{link_id}", response_model=FriendLinkOut, summary="修改友链")
async def update_link(link_id: int, payload: FriendLinkIn, user: CurrentUser, db: DbSession) -> FriendLinkOut:
    link = await db.get(FriendLink, link_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="友链不存在")
    for key, value in payload.model_dump().items():
        setattr(link, key, value)
    await db.commit()
    await db.refresh(link)
    return FriendLinkOut.model_validate(link)


@router.delete("/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除友链")
async def delete_link(link_id: int, user: CurrentUser, db: DbSession) -> None:
    link = await db.get(FriendLink, link_id)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="友链不存在")
    await db.delete(link)
    await db.commit()


@admin_router.get("", response_model=GateOut, summary="访问门禁状态（管理员）")
async def get_gates(db: DbSession, _: CurrentUser) -> GateOut:
    return GateOut(**await GateService(db).snapshot())


@admin_router.put("/{key}", response_model=GateOut, summary="切换访问门禁开关（管理员）")
async def set_gate(key: str, payload: GateUpdate, db: DbSession, _: CurrentUser) -> GateOut:
    if key not in _GATE_KEYS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="开关不存在")
    return GateOut(**await GateService(db).set(key, payload.enabled))
