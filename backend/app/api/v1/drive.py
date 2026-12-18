"""Netdisk router - admin upload/manage plus downloads of shared files.

Two audiences live in one module on purpose:

* ``/admin/drive`` - everything behind ``CurrentUser``: upload, rename, the
  public toggle, delete.
* ``/drive`` - listing and download.  The per-file switch decides whether an
  anonymous visitor may fetch the bytes, but the site-wide read gate still
  applies: a private deployment (``SITE_PUBLIC=false``) keeps everything behind
  a login, otherwise sequential ids would be enumerable.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, OptionalUser, ReadAccess
from app.models.drive import DriveFile
from app.schemas import DriveFileOut, DriveShareUpdate, DriveUpdate, Page, PageMeta
from app.services.drive import (
    DriveEmpty,
    DriveTooLarge,
    delete_drive_file,
    is_image,
    store_drive_file,
)

router = APIRouter(prefix="/drive", tags=["drive"])
admin_router = APIRouter(prefix="/admin/drive", tags=["drive"])


def _download_url(file_id: int, filename: str) -> str:
    """下载链接里带上文件名，浏览器另存为时才有意义的默认名（中文也能正常显示）。"""
    return f"{settings.drive_url.rstrip('/')}/{file_id}/{quote(filename)}"


def _content_disposition(filename: str, inline: bool = False) -> str:
    """RFC 6266: ASCII fallback + UTF-8 filename* for CJK names."""
    ascii_name = filename.encode("ascii", "ignore").decode() or "download"
    ascii_name = ascii_name.replace('"', "")
    disposition = "inline" if inline else "attachment"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


def _out(item: DriveFile) -> DriveFileOut:
    return DriveFileOut(
        id=item.id,
        filename=item.filename,
        url=_download_url(item.id, item.filename),
        mime_type=item.mime_type,
        ext=item.ext,
        size_bytes=item.size_bytes,
        sha256=item.sha256,
        is_public=item.is_public,
        is_image=is_image(item.mime_type, item.ext),
        download_count=item.download_count,
        remark=item.remark,
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


# --- admin ----------------------------------------------------------------


@admin_router.post(
    "",
    response_model=DriveFileOut,
    status_code=status.HTTP_201_CREATED,
    summary="上传文件（管理员）",
)
async def upload_file(
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(..., description="任意文件，默认上限 512MB"),
    is_public: bool = Query(False, description="上传后立即对外开放下载"),
) -> DriveFileOut:
    try:
        stored = await store_drive_file(file)
    except DriveTooLarge as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)
        ) from exc
    except DriveEmpty as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    item = DriveFile(
        filename=stored.filename,
        stored_path=stored.stored_path,
        mime_type=stored.mime_type,
        ext=stored.ext,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        is_public=is_public,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return _out(item)


@admin_router.get("", response_model=Page[DriveFileOut], summary="文件列表（管理员）")
async def list_files(
    user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, description="按文件名或备注搜索"),
    visibility: str | None = Query(None, pattern="^(public|private)$"),
) -> Page[DriveFileOut]:
    stmt = select(DriveFile)
    count_stmt = select(func.count(DriveFile.id))

    if q:
        like = f"%{q.strip()}%"
        clause = or_(DriveFile.filename.like(like), DriveFile.remark.like(like))
        stmt = stmt.where(clause)
        count_stmt = count_stmt.where(clause)
    if visibility == "public":
        stmt = stmt.where(DriveFile.is_public.is_(True))
        count_stmt = count_stmt.where(DriveFile.is_public.is_(True))
    elif visibility == "private":
        stmt = stmt.where(DriveFile.is_public.is_(False))
        count_stmt = count_stmt.where(DriveFile.is_public.is_(False))

    total = (await db.execute(count_stmt)).scalar_one()
    stmt = (
        stmt.order_by(DriveFile.created_at.desc(), DriveFile.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    rows = list((await db.execute(stmt)).scalars())
    return Page(
        items=[_out(row) for row in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


@admin_router.get("/stats", summary="磁盘用量（管理员）")
async def drive_stats(user: CurrentUser, db: DbSession) -> dict[str, int]:
    total, count = (
        await db.execute(
            select(func.coalesce(func.sum(DriveFile.size_bytes), 0), func.count(DriveFile.id))
        )
    ).one()
    shared, shared_count = (
        await db.execute(
            select(
                func.coalesce(func.sum(DriveFile.size_bytes), 0),
                func.count(DriveFile.id),
            ).where(DriveFile.is_public.is_(True))
        )
    ).one()
    return {
        "total_bytes": int(total or 0),
        "file_count": int(count or 0),
        "public_bytes": int(shared or 0),
        "public_count": int(shared_count or 0),
        "max_upload_mb": settings.drive_max_upload_mb,
    }


@admin_router.get("/{file_id}", response_model=DriveFileOut, summary="文件详情（管理员）")
async def get_file(file_id: int, user: CurrentUser, db: DbSession) -> DriveFileOut:
    item = await db.get(DriveFile, file_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")
    return _out(item)


@admin_router.patch("/{file_id}", response_model=DriveFileOut, summary="改名 / 备注（管理员）")
async def update_file(
    file_id: int, payload: DriveUpdate, user: CurrentUser, db: DbSession
) -> DriveFileOut:
    item = await db.get(DriveFile, file_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")

    if payload.filename is not None:
        from app.services.drive import clean_filename, guess_mime

        name = clean_filename(payload.filename)
        if not name:
            raise HTTPException(status_code=422, detail="文件名不能为空")
        item.filename = name
        item.mime_type = guess_mime(name, item.mime_type)
        suffix = Path(name).suffix.lower().lstrip(".")
        item.ext = suffix if len(suffix) <= 12 else item.ext
    if payload.remark is not None:
        item.remark = payload.remark.strip() or None

    await db.commit()
    await db.refresh(item)
    return _out(item)


@admin_router.put("/{file_id}/share", response_model=DriveFileOut, summary="对外开放开关")
async def share_file(
    file_id: int, payload: DriveShareUpdate, user: CurrentUser, db: DbSession
) -> DriveFileOut:
    item = await db.get(DriveFile, file_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")
    item.is_public = payload.is_public
    await db.commit()
    await db.refresh(item)
    return _out(item)


@admin_router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除文件（管理员）")
async def delete_file(file_id: int, user: CurrentUser, db: DbSession) -> None:
    item = await db.get(DriveFile, file_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")
    stored_path = item.stored_path
    await db.delete(item)
    await db.commit()
    delete_drive_file(stored_path)


# --- public ---------------------------------------------------------------


@router.get("", response_model=Page[DriveFileOut], summary="公开文件列表")
async def list_public_files(
    db: DbSession,
    _: ReadAccess,
    page: int = Query(1, ge=1),
    size: int = Query(24, ge=1, le=100),
    q: str | None = Query(None),
) -> Page[DriveFileOut]:
    """Only files the owner explicitly shared show up here.

    Reads go through the same gate as the rest of the blog: in private mode
    (``SITE_PUBLIC=false``) an anonymous caller gets 401 rather than a listing.
    """
    stmt = select(DriveFile).where(DriveFile.is_public.is_(True))
    count_stmt = select(func.count(DriveFile.id)).where(DriveFile.is_public.is_(True))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(DriveFile.filename.like(like))
        count_stmt = count_stmt.where(DriveFile.filename.like(like))

    total = (await db.execute(count_stmt)).scalar_one()
    stmt = (
        stmt.order_by(DriveFile.created_at.desc(), DriveFile.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    rows = list((await db.execute(stmt)).scalars())
    return Page(
        items=[_out(row) for row in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


# 只有这些类型允许 inline 打开。HTML / SVG / XML 等能执行脚本的文件一律强制
# attachment，避免公开文件在同源下被浏览器当页面渲染（存储型 XSS）。
_INLINE_SAFE_TYPES = {
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "image/bmp",
    "image/avif",
    "application/pdf",
}


@router.get("/{file_id}/{filename:path}", summary="下载文件")
async def download_file(
    file_id: int,
    filename: str,
    db: DbSession,
    user: OptionalUser,
    inline: bool = Query(False, description="图片/PDF 可要求浏览器内联打开"),
    download: bool = Query(True, description="下载计数；预览请求传 false"),
) -> FileResponse:
    item = await db.get(DriveFile, file_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在")

    # 匿名只有在「文件已开放」且「站点处于公开读阶段」时才能下。
    # SITE_PUBLIC=false 永远优先，否则私有部署里顺序 id 就能被枚举下载。
    if user is None and not (item.is_public and settings.anonymous_read_allowed):
        detail = "该文件未开放下载" if not item.is_public else "站点未公开，请先登录"
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    target = (settings.drive_root / item.stored_path).resolve()
    try:
        target.relative_to(settings.drive_root.resolve())
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件不存在") from None
    if not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文件已丢失")

    if download:
        item.download_count = (item.download_count or 0) + 1
        await db.commit()

    media_type, _ = mimetypes.guess_type(item.filename)
    effective_type = media_type or item.mime_type
    allow_inline = inline and effective_type in _INLINE_SAFE_TYPES
    headers = {
        "Content-Disposition": _content_disposition(item.filename, inline=allow_inline),
        # 私有文件不要让 CDN/代理缓存，公开文件可以。
        "Cache-Control": "public, max-age=3600" if item.is_public else "private, no-store",
    }
    return FileResponse(
        target,
        media_type=effective_type,
        headers=headers,
    )
