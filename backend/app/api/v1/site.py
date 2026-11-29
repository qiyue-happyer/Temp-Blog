"""Site router - config / about / friend links (8 endpoints)."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.core.deps import CurrentUser, DbSession, ReadAccess
from app.models.friend_link import FriendLink
from app.schemas import (
    AboutOut,
    AboutUpdate,
    FriendLinkIn,
    FriendLinkOut,
    GateOut,
    GateUpdate,
    SiteConfigOut,
    SiteConfigUpdate,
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
async def list_links(db: DbSession, _: ReadAccess, include_hidden: bool = False) -> list[FriendLinkOut]:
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
