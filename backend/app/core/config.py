"""Application settings loaded from environment / .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (this file lives at backend/app/core/config.py)
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed application configuration.

    Every value can be overridden through the environment or ``backend/.env``.
    Relative paths are resolved against ``backend/`` so the project stays
    relocatable (第 8 章 portable requirement).
    """

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8-sig",
        extra="ignore",
        case_sensitive=False,
    )

    # --- runtime -----------------------------------------------------------
    app_env: str = "development"
    site_url: str = "http://localhost:5173"
    log_level: str = "INFO"

    # --- database ----------------------------------------------------------
    database_url: str = (
        "mysql+asyncmy://purin:CHANGE_ME@127.0.0.1:3306/purin_blog?charset=utf8mb4"
    )
    db_echo: bool = False

    # --- security ----------------------------------------------------------
    secret_key: str = "dev-only-insecure-secret-key"
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    cookie_domain: str = ""

    # --- bootstrap admin ---------------------------------------------------
    admin_username: str = "admin"
    admin_password: str = ""

    # --- feature gates (第 4 章) -------------------------------------------
    site_public: bool = False
    allow_anonymous_read: bool = False
    allow_anonymous_write: bool = False

    # --- paths -------------------------------------------------------------
    media_root: Path = Path("../data/media")
    media_url: str = "/media"
    frontend_dist: Path = Path("../frontend/dist")
    log_dir: Path = Path("../data/logs")

    # --- netdisk (第 10 章) -------------------------------------------------
    # 文件不进静态目录：下载要过权限检查，开放与否是每个文件自己的开关。
    drive_root: Path = Path("../data/drive")
    drive_url: str = "/api/v1/drive"
    drive_max_upload_mb: int = 512

    # --- uploads -----------------------------------------------------------
    max_upload_mb: int = 10

    # --- rate limits -------------------------------------------------------
    login_rate_limit: str = "10/minute"
    comment_rate_limit: str = "5/minute"

    @field_validator("media_root", "frontend_dist", "log_dir", "drive_root", mode="after")
    @classmethod
    def _absolutize(cls, value: Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            path = (BACKEND_DIR / path).resolve()
        return path

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @property
    def docs_enabled(self) -> bool:
        return not self.is_production

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def drive_max_upload_bytes(self) -> int:
        return self.drive_max_upload_mb * 1024 * 1024

    @property
    def anonymous_read_allowed(self) -> bool:
        """Anonymous reads are only possible once the site is public AND the
        read switch is on.  ``SITE_PUBLIC`` being false always wins."""
        return self.site_public and self.allow_anonymous_read

    @property
    def anonymous_write_allowed(self) -> bool:
        return self.site_public and self.allow_anonymous_write


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

__all__ = ["Settings", "get_settings", "settings", "BACKEND_DIR"]
