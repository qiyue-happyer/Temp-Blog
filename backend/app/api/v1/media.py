"""Media router - upload / list / delete (3 endpoints)."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.models.media import Media
from app.schemas import MediaOut, Page, PageMeta
from app.services.media import UnsupportedImage, delete_media_files, store_image

router = APIRouter(prefix="/media", tags=["media"])


def _out(media: Media) -> MediaOut:
    base = settings.media_url.rstrip("/")
    return MediaOut(
        id=media.id,
        filename=media.filename,
        url=f"{base}/{media.stored_path}",
        thumb_url=f"{base}/{media.thumb_path}" if media.thumb_path else None,
        mime_type=media.mime_type,
        size_bytes=media.size_bytes,
        width=media.width,
        height=media.height,
        ref_count=media.ref_count,
        uploaded_at=media.uploaded_at,
    )


@router.post("", response_model=MediaOut, status_code=status.HTTP_201_CREATED, summary="上传图片")
async def upload_media(
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(..., description="图片文件，最大 10MB"),
) -> MediaOut:
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )

    try:
        stored = store_image(data, file.filename or "image")
    except UnsupportedImage as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc

    # 秒传：同一 sha256 已存在则直接复用记录，不重复落盘。
    existing = await db.execute(select(Media).where(Media.sha256 == stored.sha256).limit(1))
    found = existing.scalar_one_or_none()
    if found is not None:
        delete_media_files(stored.stored_path, stored.thumb_path)
        return _out(found)

    media = Media(
        filename=file.filename or "image",
        stored_path=stored.stored_path,
        thumb_path=stored.thumb_path,
        mime_type=stored.mime_type,
        size_bytes=stored.size_bytes,
        width=stored.width,
        height=stored.height,
        sha256=stored.sha256,
        ref_count=0,
    )
    db.add(media)
    await db.commit()
    await db.refresh(media)
    return _out(media)


@router.get("", response_model=Page[MediaOut], summary="媒体列表")
async def list_media(
    db: DbSession,
    _: CurrentUser,
    page: int = Query(1, ge=1),
    size: int = Query(24, ge=1, le=100),
    mime: str | None = Query(None, description="按 MIME 前缀筛选，如 image/"),
) -> Page[MediaOut]:
    stmt = select(Media)
    count_stmt = select(func.count(Media.id))
    if mime:
        stmt = stmt.where(Media.mime_type.like(f"{mime}%"))
        count_stmt = count_stmt.where(Media.mime_type.like(f"{mime}%"))

    total = (await db.execute(count_stmt)).scalar_one()
    stmt = stmt.order_by(Media.uploaded_at.desc(), Media.id.desc()).offset((page - 1) * size).limit(size)
    rows = list((await db.execute(stmt)).scalars())
    return Page(
        items=[_out(m) for m in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除媒体")
async def delete_media(
    media_id: int,
    user: CurrentUser,
    db: DbSession,
    force: bool = Query(False, description="存在引用时强制删除"),
) -> None:
    media = await db.get(Media, media_id)
    if media is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="媒体不存在")

    if media.ref_count > 0 and not force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"该图片被 {media.ref_count} 篇文章引用，确认删除请传 force=true",
        )

    delete_media_files(media.stored_path, media.thumb_path)
    await db.delete(media)
    await db.commit()
