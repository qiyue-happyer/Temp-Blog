"""Netdisk storage helpers: stream to disk, sniff the mime, clean up."""

from __future__ import annotations

import hashlib
import mimetypes
import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings

# 8 MiB reads keep memory flat regardless of file size.
CHUNK = 8 * 1024 * 1024
_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')
_EXT_RE = re.compile(r"^[a-z0-9]{1,12}$")


class DriveTooLarge(ValueError):
    """Raised when the upload exceeds DRIVE_MAX_UPLOAD_MB."""


class DriveEmpty(ValueError):
    """Raised for a zero-byte upload."""


@dataclass(slots=True)
class StoredDriveFile:
    filename: str
    stored_path: str
    mime_type: str
    ext: str
    size_bytes: int
    sha256: str


def clean_filename(raw: str) -> str:
    """Browser-supplied name -> something safe to echo back and to render."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = _UNSAFE.sub("_", name).strip().strip(".")
    if not name:
        name = "未命名文件"
    if len(name) > 200:
        stem, dot, suffix = name.rpartition(".")
        if dot and 0 < len(suffix) <= 12:
            name = f"{stem[: 200 - len(suffix) - 1]}.{suffix}"
        else:
            name = name[:200]
    return name


def _split_ext(filename: str) -> str:
    suffix = Path(filename).suffix.lower().lstrip(".")
    return suffix if _EXT_RE.match(suffix) else ""


def guess_mime(filename: str, fallback: str | None = None) -> str:
    guessed, _ = mimetypes.guess_type(filename)
    # ``guess_type`` happily returns text/* for exotic suffixes; the fallback
    # from the browser is usually more accurate for things like .md or .toml.
    if guessed:
        return guessed
    if fallback and "/" in fallback:
        return fallback
    return "application/octet-stream"


async def store_drive_file(upload: UploadFile) -> StoredDriveFile:
    """Stream one upload to ``DRIVE_ROOT`` while hashing it.

    Reading in chunks (instead of ``await file.read()``) matters here: the
    netdisk accepts files far larger than the image library's 10 MB ceiling, and
    buffering 200 MB in RAM per concurrent upload would fall over fast.
    """
    filename = clean_filename(upload.filename or "")
    ext = _split_ext(filename)
    now = datetime.now()
    rel_dir = Path(f"{now:%Y}/{now:%m}")
    abs_dir = settings.drive_root / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)

    token = secrets.token_hex(8)
    rel_path = rel_dir / (f"{token}.{ext}" if ext else token)
    target = settings.drive_root / rel_path

    digest = hashlib.sha256()
    size = 0
    limit = settings.drive_max_upload_bytes

    try:
        with target.open("wb") as handle:
            while True:
                chunk = await upload.read(CHUNK)
                if not chunk:
                    break
                size += len(chunk)
                if size > limit:
                    raise DriveTooLarge(
                        f"文件超过 {settings.drive_max_upload_mb}MB 限制"
                    )
                digest.update(chunk)
                handle.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise

    if size == 0:
        target.unlink(missing_ok=True)
        raise DriveEmpty("空文件不能上传")

    return StoredDriveFile(
        filename=filename,
        stored_path=rel_path.as_posix(),
        mime_type=guess_mime(filename, upload.content_type),
        ext=ext,
        size_bytes=size,
        sha256=digest.hexdigest(),
    )


def delete_drive_file(stored_path: str) -> None:
    """Best-effort removal guarded against path traversal."""
    target = (settings.drive_root / stored_path).resolve()
    try:
        target.relative_to(settings.drive_root.resolve())
    except ValueError:
        return
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass


def is_image(mime_type: str, ext: str) -> bool:
    if mime_type.startswith("image/"):
        return True
    return ext in {"png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "avif"}


__all__ = [
    "DriveEmpty",
    "DriveTooLarge",
    "StoredDriveFile",
    "clean_filename",
    "delete_drive_file",
    "guess_mime",
    "is_image",
    "store_drive_file",
]
