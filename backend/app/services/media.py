"""Media ingestion: magic-number validation, WebP conversion, thumbnails."""

from __future__ import annotations

import hashlib
import io
import secrets
import warnings
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings

# 解码上限 40MP：更大的位图不是博客图片的合理尺寸，解码时会吃掉大量内存
# （小文件、超大分辨率的「解压炸弹」式图片）。
Image.MAX_IMAGE_PIXELS = 40_000_000

THUMB_MAX = (480, 480)
FULL_MAX = (2400, 2400)
WEBP_QUALITY = 86
THUMB_QUALITY = 78

# magic bytes -> canonical extension.  Deliberately narrow: this blog only
# publishes images, and 第 11.5 验收要求"改扩展名的非图片被魔数拦下".
_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"RIFF", "webp"),  # RIFF....WEBP - checked below
    (b"BM", "bmp"),
)


class UnsupportedImage(ValueError):
    """Raised when the payload is not a decodable raster image."""


@dataclass(slots=True)
class StoredImage:
    stored_path: str      # relative to MEDIA_ROOT, e.g. "2026/11/abc.webp"
    thumb_path: str | None
    url: str
    thumb_url: str | None
    width: int
    height: int
    size_bytes: int
    sha256: str
    mime_type: str


def sniff_extension(head: bytes) -> str | None:
    for magic, ext in _MAGIC:
        if head.startswith(magic):
            if ext == "webp" and head[8:12] != b"WEBP":
                continue
            return ext
    return None


def _open_image(data: bytes) -> Image.Image:
    try:
        with warnings.catch_warnings():
            # 超过 MAX_IMAGE_PIXELS 时 PIL 默认只发 warning 继续解码（>2 倍才报错），
            # 这里把 warning 也升级成错误，严格拒绝超大位图。
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            image.load()
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise UnsupportedImage("文件不是有效的图片或尺寸过大") from exc
    return image


def _to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "LA", "P"):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    return image.convert("RGB")


def store_image(data: bytes, original_name: str) -> StoredImage:
    """Validate, normalise and persist one upload. Raises ``UnsupportedImage``."""
    if not data:
        raise UnsupportedImage("空文件")
    if len(data) > settings.max_upload_bytes:
        raise UnsupportedImage(f"文件超过 {settings.max_upload_mb}MB 限制")
    if sniff_extension(data[:16]) is None:
        raise UnsupportedImage("文件头不是受支持的图片格式")

    image = _open_image(data)
    image = ImageOps.exif_transpose(image)  # 剔除 EXIF 方向并丢弃其余元数据

    full = _to_rgb(image)
    full.thumbnail(FULL_MAX, Image.Resampling.LANCZOS)

    now = datetime.now()
    rel_dir = Path(f"{now:%Y}/{now:%m}")
    stem = f"{now:%d}-{secrets.token_hex(6)}"
    abs_dir = settings.media_root / rel_dir
    abs_dir.mkdir(parents=True, exist_ok=True)

    full_rel = rel_dir / f"{stem}.webp"
    full.save(settings.media_root / full_rel, format="WEBP", quality=WEBP_QUALITY, method=4)

    thumb_rel: Path | None = None
    thumb = full.copy()
    thumb.thumbnail(THUMB_MAX, Image.Resampling.LANCZOS)
    thumb_rel = rel_dir / f"{stem}.thumb.webp"
    thumb.save(settings.media_root / thumb_rel, format="WEBP", quality=THUMB_QUALITY, method=4)

    stored_bytes = (settings.media_root / full_rel).stat().st_size
    digest = hashlib.sha256(data).hexdigest()

    url = f"{settings.media_url.rstrip('/')}/{full_rel.as_posix()}"
    thumb_url = f"{settings.media_url.rstrip('/')}/{thumb_rel.as_posix()}"
    return StoredImage(
        stored_path=full_rel.as_posix(),
        thumb_path=thumb_rel.as_posix(),
        url=url,
        thumb_url=thumb_url,
        width=full.width,
        height=full.height,
        size_bytes=stored_bytes,
        sha256=digest,
        mime_type="image/webp",
    )


def delete_media_files(stored_path: str, thumb_path: str | None) -> None:
    """Best-effort removal; a missing file is not an error."""
    for rel in filter(None, (stored_path, thumb_path)):
        target = (settings.media_root / rel).resolve()
        try:
            target.relative_to(settings.media_root.resolve())
        except ValueError:
            continue  # 防止路径穿越删除 MEDIA_ROOT 之外的文件
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass


def human_size(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"
