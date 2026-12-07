"""One-click backup endpoints for the admin panel.

``/admin/backup`` is the whole surface: list what is on disk, pack a fresh
archive, download one, delete one.  Everything sits behind ``CurrentUser`` -
an archive contains every post, every comment and the user table, so it is the
most sensitive file the site produces.

The heavy lifting lives in :mod:`app.services.backup`; this module only maps
errors onto HTTP status codes.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.schemas import (
    BackupCreatedOut,
    BackupCreateRequest,
    BackupEntryOut,
    BackupListOut,
)
from app.services import backup as svc

logger = logging.getLogger("app")

router = APIRouter(prefix="/admin/backup", tags=["backup"])


def _dir_bytes(path: Path) -> int:
    """Total size of a directory tree; 0 when it does not exist yet."""
    if not path.is_dir():
        return 0
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                continue
    return total


@router.get("", response_model=BackupListOut, summary="备份列表")
async def list_backups(user: CurrentUser) -> BackupListOut:
    del user  # admin-only; identity is not otherwise needed
    target = svc.parse_database_url(settings.database_url)
    return BackupListOut(
        supported=True,
        root=svc.backup_root_display(),
        keep=svc.DEFAULT_KEEP,
        database=target.database,
        mysqldump=svc._mysqldump_binary() is not None,
        media_bytes=_dir_bytes(settings.media_root),
        drive_bytes=_dir_bytes(settings.drive_root),
        items=[
            BackupEntryOut(
                filename=entry.filename,
                size_bytes=entry.size_bytes,
                created_at=entry.created_at,
                includes=entry.includes,
            )
            for entry in svc.list_backups()
        ],
    )


@router.post(
    "",
    response_model=BackupCreatedOut,
    status_code=status.HTTP_201_CREATED,
    summary="立即打包",
)
async def create_backup(
    payload: BackupCreateRequest, user: CurrentUser, db: DbSession
) -> BackupCreatedOut:
    del user
    try:
        result = await svc.create_backup(
            db,
            svc.BackupOptions(
                include_media=payload.include_media,
                include_drive=payload.include_drive,
            ),
        )
    except svc.BackupError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - unexpected dump failure
        logger.exception("打包失败")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"打包失败：{exc}"[:300],
        ) from exc

    return BackupCreatedOut(
        filename=result.filename,
        size_bytes=result.size_bytes,
        created_at=result.created_at,
        duration_ms=result.duration_ms,
        includes=result.includes,
        warnings=result.warnings,
    )


@router.get("/{filename}", summary="下载备份")
async def download_backup(filename: str, user: CurrentUser) -> FileResponse:
    del user
    try:
        path = svc.resolve_backup(filename)
    except svc.BackupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return FileResponse(
        path,
        media_type="application/zip",
        filename=path.name,
        headers={
            # 备份是私有内容，任何 CDN / 代理都不该留副本。
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{filename}", status_code=status.HTTP_204_NO_CONTENT, summary="删除备份")
async def delete_backup(filename: str, user: CurrentUser) -> None:
    del user
    try:
        svc.delete_backup(filename)
    except svc.BackupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
