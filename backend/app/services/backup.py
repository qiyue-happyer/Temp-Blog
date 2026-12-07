"""One-click site backup: MySQL dump + uploaded files, packed into a zip.

Why this lives in Python instead of the old PowerShell script
(``scripts/backup.ps1``): the production host is Linux, so the Windows
scheduled task and its script are dead weight there.  This module runs on both
platforms and is driven from the admin UI, which is what "one-click" needs.

The archive layout mirrors what ``scripts/restore.ps1`` expects, so a backup
taken here can be restored by the existing tooling:

    purin_blog_20260101-030000.zip
    ├── manifest.json        # 生成时间、版本、行数统计、缺失提示
    ├── database.sql         # mysqldump --single-transaction（含 CREATE TABLE）
    ├── env.example          # 迁移到新服务器时重建 .env 的模板
    └── files/media/…        # 上传的图片（可选）
        files/drive/…        # 网盘文件（可选）

``mysqldump`` is preferred because it keeps every MySQL detail (routines,
triggers, AUTO_INCREMENT) intact.  When the binary is missing - the app may be
deployed on a panel image that only ships the client library - the dump falls
back to a pure-Python writer built on the SQLAlchemy connection, so the button
never becomes a dead end.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import BACKEND_DIR, settings

# backend/app/services/backup.py -> project root (two levels above backend/)
PROJECT_ROOT = BACKEND_DIR.parent

BACKUP_ROOT = PROJECT_ROOT / "data" / "backups"
ENV_EXAMPLE = BACKEND_DIR / ".env.example"

# 备份文件命名：purin_blog_20260101-030000.zip，排序即时间序。
NAME_PATTERN = re.compile(r"^purin_blog_(\d{8}-\d{6})\.zip$")

# 只打包数据库时也允许「只下 SQL」，这是迁移时最常用的一种。
SQL_SUFFIX = ".sql"

DEFAULT_KEEP = 7

# 单次打包允许的最长时间：mysqldump 卡住时不要把 worker 线程一起拖死。
DUMP_TIMEOUT = 300


class BackupError(RuntimeError):
    """Raised when a backup cannot be produced; the message is user-facing."""


@dataclass(slots=True)
class DumpTarget:
    """Connection details parsed back out of ``settings.database_url``."""

    host: str
    port: int
    user: str
    password: str
    database: str
    unix_socket: str = ""


@dataclass(slots=True)
class BackupOptions:
    include_media: bool = True
    include_drive: bool = True


@dataclass(slots=True)
class BackupResult:
    filename: str
    size_bytes: int
    created_at: datetime
    duration_ms: int
    includes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class BackupEntry:
    filename: str
    size_bytes: int
    created_at: datetime
    includes: list[str] = field(default_factory=list)


# --- paths ----------------------------------------------------------------


def ensure_backup_root() -> Path:
    """Create ``data/backups`` on demand; the directory is not in the repo."""
    BACKUP_ROOT.mkdir(parents=True, exist_ok=True)
    return BACKUP_ROOT


def resolve_backup(filename: str) -> Path:
    """Map a filename from the UI back to a real file, refusing traversal.

    Only names that match :data:`NAME_PATTERN` are accepted, so ``../`` and
    absolute paths can never reach the download endpoint.
    """
    if not NAME_PATTERN.match(filename):
        raise BackupError("备份文件名不合法")
    path = (ensure_backup_root() / filename).resolve()
    try:
        path.relative_to(BACKUP_ROOT.resolve())
    except ValueError:  # pragma: no cover - NAME_PATTERN already forbids this
        raise BackupError("备份文件名不合法") from None
    if not path.is_file():
        raise BackupError("备份文件不存在")
    return path


def _stamp(path: Path) -> datetime:
    match = NAME_PATTERN.match(path.name)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y%m%d-%H%M%S")
        except ValueError:
            pass
    return datetime.fromtimestamp(path.stat().st_mtime)


def list_backups() -> list[BackupEntry]:
    """Newest first.  A corrupt zip simply shows no ``includes``."""
    root = ensure_backup_root()
    entries: list[BackupEntry] = []
    for path in root.iterdir():
        if not path.is_file() or not NAME_PATTERN.match(path.name):
            continue
        entries.append(
            BackupEntry(
                filename=path.name,
                size_bytes=path.stat().st_size,
                created_at=_stamp(path),
                includes=_includes_of(path),
            )
        )
    entries.sort(key=lambda item: item.created_at, reverse=True)
    return entries


def _includes_of(path: Path) -> list[str]:
    """Peek at the archive so the UI can say 数据库 / 图片 / 网盘 per row."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return []
    includes = []
    if any(name.endswith(".sql") for name in names):
        includes.append("database")
    if any(name.startswith("files/media/") for name in names):
        includes.append("media")
    if any(name.startswith("files/drive/") for name in names):
        includes.append("drive")
    return includes


def delete_backup(filename: str) -> None:
    resolve_backup(filename).unlink()


def prune(keep: int = DEFAULT_KEEP) -> list[str]:
    """Keep the newest ``keep`` archives, delete the rest. Returns removed names."""
    if keep < 1:
        return []
    removed: list[str] = []
    for entry in list_backups()[keep:]:
        try:
            delete_backup(entry.filename)
            removed.append(entry.filename)
        except (BackupError, OSError):
            continue
    return removed


# --- database -------------------------------------------------------------


def parse_database_url(url: str) -> DumpTarget:
    """Turn ``mysql+asyncmy://user:pass@host:port/db?…`` into CLI arguments.

    Percent-encoded credentials are decoded: a password containing ``@`` or
    ``:`` is quoted in the URL and must reach mysqldump verbatim.
    """
    parts = urlsplit(url)
    database = unquote(parts.path.lstrip("/"))
    if not database:
        raise BackupError("DATABASE_URL 里没有数据库名，无法打包")
    return DumpTarget(
        host=parts.hostname or "127.0.0.1",
        port=parts.port or 3306,
        user=unquote(parts.username or "root"),
        password=unquote(parts.password or ""),
        database=database,
        unix_socket=unquote(parts.query.split("unix_socket=")[1].split("&")[0])
        if "unix_socket=" in parts.query
        else "",
    )


def _mysqldump_binary() -> str | None:
    """Look for mysqldump on PATH and next to the common install roots."""
    found = shutil.which("mysqldump")
    if found:
        return found
    candidates = [
        "/usr/bin/mysqldump",
        "/usr/local/bin/mysqldump",
        "/usr/local/mysql/bin/mysqldump",
        r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe",
        r"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe",
        r"C:\xampp\mysql\bin\mysqldump.exe",
    ]
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    return None


def _run_mysqldump(target: DumpTarget, destination: Path) -> None:
    """Blocking call - always invoked through :func:`asyncio.to_thread`."""
    binary = _mysqldump_binary()
    if binary is None:
        raise BackupError("服务器上没有 mysqldump")

    args = [
        binary,
        f"--host={target.host}",
        f"--port={target.port}",
        f"--user={target.user}",
        "--single-transaction",
        "--quick",
        "--routines",
        "--triggers",
        "--no-tablespaces",
        "--default-character-set=utf8mb4",
        "--set-gtid-purged=OFF",
        "--databases",
        target.database,
    ]
    if target.unix_socket:
        args.append(f"--socket={target.unix_socket}")

    # MYSQL_PWD keeps the password off the process list (mysqldump itself warns
    # about -p on the command line, and the panel logs the full command).
    env = {**os.environ, "MYSQL_PWD": target.password}
    completed = subprocess.run(  # noqa: S603 - fixed binary, arguments from settings
        args,
        env=env,
        capture_output=True,
        text=True,
        timeout=DUMP_TIMEOUT,
        check=False,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        # mysqldump writes the --set-gtid-purged warning to stderr even on success,
        # so the return code is the only trustworthy signal.
        raise BackupError(f"mysqldump 失败：{detail[:300] or completed.returncode}")

    with destination.open("w", encoding="utf-8") as handle:
        handle.write(completed.stdout)


async def _python_dump(db: AsyncSession, destination: Path) -> None:
    """Fallback dump used when mysqldump is not installed.

    Good enough for a personal blog (tables, indexes, rows), but it does not
    reproduce routines/triggers or the exact AUTO_INCREMENT counters - which is
    why mysqldump is tried first and its absence is reported as a warning.
    """
    tables = list(
        (
            await db.execute(
                text(
                    "SELECT TABLE_NAME FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
                    "ORDER BY TABLE_NAME"
                )
            )
        ).scalars()
    )
    if not tables:
        raise BackupError("数据库里没有表，无法打包")

    lines = [
        "-- 由 Python 兜底导出（服务器未安装 mysqldump）",
        f"-- 生成时间：{datetime.now():%Y-%m-%d %H:%M:%S}",
        "SET NAMES utf8mb4;",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "",
    ]
    for table in tables:
        create_row = (
            await db.execute(text(f"SHOW CREATE TABLE `{table}`"))
        ).first()
        if create_row is None:
            continue
        ddl = create_row[1]
        lines.append(f"DROP TABLE IF EXISTS `{table}`;")
        lines.append(f"{ddl};")
        rows = (await db.execute(text(f"SELECT * FROM `{table}`"))).mappings().all()
        if rows:
            columns = ", ".join(f"`{name}`" for name in rows[0].keys())
            for row in rows:
                values = []
                for value in row.values():
                    if value is None:
                        values.append("NULL")
                    elif isinstance(value, (int, float)):
                        values.append(str(value))
                    elif isinstance(value, (bytes, bytearray)):
                        values.append("0x" + value.hex())
                    else:
                        escaped = (
                            str(value)
                            .replace("\\", "\\\\")
                            .replace("'", "\\'")
                            .replace("\n", "\\n")
                            .replace("\r", "\\r")
                            .replace("\x1a", "\\Z")
                        )
                        values.append(f"'{escaped}'")
                lines.append(f"INSERT INTO `{table}` ({columns}) VALUES ({', '.join(values)});")
        lines.append("")
    lines.append("SET FOREIGN_KEY_CHECKS = 1;")

    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def _row_counts(db: AsyncSession) -> dict[str, int]:
    """Per-table row counts for manifest.json - restore checks against these."""
    tables = list(
        (
            await db.execute(
                text(
                    "SELECT TABLE_NAME FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE' "
                    "ORDER BY TABLE_NAME"
                )
            )
        ).scalars()
    )
    counts: dict[str, int] = {}
    for table in tables:
        try:
            total = (
                await db.execute(text(f"SELECT COUNT(*) FROM `{table}`"))
            ).scalar_one()
            counts[table] = int(total)
        except Exception:  # pragma: no cover - a broken table must not fail the dump
            counts[table] = -1
    return counts


# --- archive --------------------------------------------------------------


def _add_tree(archive: zipfile.ZipFile, source: Path, prefix: str) -> tuple[int, int]:
    """Zip ``source`` under ``prefix``. Returns (file count, bytes)."""
    count = 0
    total = 0
    if not source.is_dir():
        return 0, 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        archive.write(path, f"{prefix}/{path.relative_to(source).as_posix()}")
        count += 1
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return count, total


async def create_backup(
    db: AsyncSession, options: BackupOptions | None = None, keep: int = DEFAULT_KEEP
) -> BackupResult:
    """Produce one archive and prune old ones.  Called from the admin endpoint."""
    options = options or BackupOptions()
    started = datetime.now()
    ensure_backup_root()

    with tempfile.TemporaryDirectory(prefix="purin-backup-") as workdir:
        work = Path(workdir)
        sql_path = work / "database.sql"
        warnings: list[str] = []
        includes = ["database"]

        if _mysqldump_binary() is not None:
            await asyncio.to_thread(_run_mysqldump, parse_database_url(settings.database_url), sql_path)
        else:
            warnings.append("服务器没有 mysqldump，已用 Python 兜底导出（不含存储过程/触发器）")
            await _python_dump(db, sql_path)

        counts = await _row_counts(db)
        manifest = {
            "app": "purin-blog",
            "generated_at": started.isoformat(timespec="seconds"),
            "database": parse_database_url(settings.database_url).database,
            "tables": counts,
            "includes": includes,
            "warnings": warnings,
            "note": (
                "恢复：./scripts/restore.sh <本压缩包>（Linux），"
                "或 scripts/restore.ps1（Windows）。"
                "也可直接 mysql < database.sql 导入。"
            ),
        }

        stamp = started.strftime("%Y%m%d-%H%M%S")
        final = ensure_backup_root() / f"purin_blog_{stamp}.zip"
        partial = final.with_suffix(".zip.part")

        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(sql_path, "database.sql")
            if ENV_EXAMPLE.is_file():
                archive.write(ENV_EXAMPLE, "env.example")
            # .env 里有数据库密码，绝不进备份包——迁移时按 env.example 重填即可。

            if options.include_media:
                files, _ = _add_tree(archive, settings.media_root, "files/media")
                if files:
                    includes.append("media")
                else:
                    warnings.append("媒体库是空的，未打包图片")
            if options.include_drive:
                files, _ = _add_tree(archive, settings.drive_root, "files/drive")
                if files:
                    includes.append("drive")
                else:
                    warnings.append("网盘目录是空的，未打包文件")

            manifest["includes"] = includes
            archive.writestr(
                "manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2)
            )

        partial.replace(final)

    size = final.stat().st_size
    prune(keep)
    return BackupResult(
        filename=final.name,
        size_bytes=size,
        created_at=started,
        duration_ms=int((datetime.now() - started).total_seconds() * 1000),
        includes=includes,
        warnings=warnings,
    )


def backup_root_display() -> str:
    """Where the archives live - shown in the admin UI for SSH users."""
    return str(BACKUP_ROOT)


def next_cleanup_hint(keep: int = DEFAULT_KEEP) -> str:
    return f"只保留最近 {keep} 份，更早的会自动删除"
