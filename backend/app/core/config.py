"""Application settings loaded from environment / .env file."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (this file lives at backend/app/core/config.py)
BACKEND_DIR = Path(__file__).resolve().parents[2]

# The fallback for a dev checkout that never wrote a .env.
LOCAL_DATABASE_URL = "mysql+asyncmy://purin:CHANGE_ME@127.0.0.1:3306/purin_blog?charset=utf8mb4"

# Hosting panels hand out MySQL URLs written for the `mysql` CLI, not for
# SQLAlchemy + asyncmy.  These are the knobs that need translating:
#   mysql://            -> mysql+asyncmy://   (the async driver we use)
#   ?ssl-mode=REQUIRED  -> ?ssl_check_hostname=false  (asyncmy has no ssl-mode)
#   ?ssl=true           -> ?ssl_check_hostname=false  (asyncmy wants a dict/bool)
# Anything left untouched is passed straight through.
_SSL_MODE_PARAMS = {"ssl-mode", "ssl_mode", "sslmode"}
_SSL_TRUE_PARAMS = {"ssl", "tls", "use_ssl"}
_SSL_TRUE_VALUES = {"1", "true", "yes", "required", "verify_ca", "verify_identity"}

# --- runtime feature-gate overrides ----------------------------------------
# Env / .env supplies the defaults.  Values persisted in site_settings by the
# admin switches are applied here at startup and on every change, so toggling
# a gate takes effect immediately - no .env edit, no restart.
GATE_KEYS = ("site_public", "allow_anonymous_read", "allow_anonymous_write")
_gate_overrides: dict[str, bool] = {}


def gate_value(key: str) -> bool:
    """Effective value of a gate: a persisted override wins over the env default."""
    if key in _gate_overrides:
        return _gate_overrides[key]
    return bool(getattr(settings, key, False))


def gate_source(key: str) -> str:
    """Where the effective value comes from - used to explain switches in the UI."""
    return "database" if key in _gate_overrides else "env"


def apply_gates(values: dict[str, bool], *, replace: bool = True) -> None:
    """Install gate overrides in memory. Called by GateService on load/change."""
    if replace:
        _gate_overrides.clear()
    _gate_overrides.update(
        {key: bool(value) for key, value in values.items() if key in GATE_KEYS}
    )


def _parse_query(query: str) -> list[tuple[str, str]]:
    """Split a raw query string without decoding it.

    ``parse_qsl`` would percent-decode the values, and re-encoding them would
    corrupt anything the panel already escaped.  Keeping the pairs verbatim
    means an untouched parameter comes back out exactly as it went in.
    """
    pairs: list[tuple[str, str]] = []
    for chunk in query.split("&"):
        if not chunk:
            continue
        key, _, value = chunk.partition("=")
        if key:
            pairs.append((key, value))
    return pairs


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
    database_url: str = LOCAL_DATABASE_URL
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
    # 全站 /api/ 的兜底限流（按真实客户端 IP），静态资源与字体不计入
    api_rate_limit: str = "600/minute"

    @model_validator(mode="after")
    def _resolve_database_url(self) -> Settings:
        """Fall back to the ``MYSQL_*`` variables hosting panels inject.

        Altare's "Connect to an app" writes ``MYSQL_URL`` (plus the individual
        ``MYSQL_HOST`` / ``MYSQL_PORT`` / ``MYSQL_USER`` / ``MYSQL_PASSWORD`` /
        ``MYSQL_DATABASE``) into the service.  When ``DATABASE_URL`` itself was
        not set we assemble it from those instead of failing with a localhost
        connection error.
        """
        if self.database_url != LOCAL_DATABASE_URL:
            return self
        url = os.environ.get("MYSQL_URL", "").strip()
        if not url:
            host = os.environ.get("MYSQL_HOST", "").strip()
            if not host:
                return self
            user = os.environ.get("MYSQL_USER", "").strip()
            password = os.environ.get("MYSQL_PASSWORD", "")
            port = os.environ.get("MYSQL_PORT", "3306").strip() or "3306"
            database = os.environ.get("MYSQL_DATABASE", "").strip()
            # quote(safe="") keeps '@' and ':' inside the password from being
            # read as URL delimiters.
            credentials = f"{quote(user, safe='')}:{quote(password, safe='')}@" if user else ""
            url = f"mysql://{credentials}{host}:{port}/{database}?ssl-mode=REQUIRED"
        normalized = self._normalize_database_url(url)
        if isinstance(normalized, str) and normalized:
            self.database_url = normalized
        return self

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: object) -> object:
        """Accept whatever the hosting panel prints and make asyncmy happy.

        Panels hand out ``mysql://user:pass@host:port/db?ssl-mode=REQUIRED``
        (the shape the ``mysql`` CLI wants).  ``asyncmy`` needs the
        ``mysql+asyncmy`` dialect and rejects ``ssl-mode`` outright, so the
        URL is rewritten here instead of asking every operator to hand-edit
        it.  A plain local URL without any of these knobs passes through
        untouched.
        """
        if not isinstance(value, str):
            return value
        raw = value.strip()
        if not raw:
            return raw
        parts = urlsplit(raw)
        scheme = parts.scheme
        if not scheme.startswith("mysql"):
            return raw
        _, _, driver = scheme.partition("+")
        if driver != "asyncmy":
            scheme = "mysql+asyncmy"
        original = _parse_query(parts.query)
        query = [
            (key, val)
            for key, val in original
            if key.lower() not in _SSL_MODE_PARAMS and key.lower() not in _SSL_TRUE_PARAMS
        ]
        tls_requested = any(
            key.lower() in _SSL_MODE_PARAMS
            or (key.lower() in _SSL_TRUE_PARAMS and val.lower() in _SSL_TRUE_VALUES)
            for key, val in original
        )
        has_ssl_hint = any(key.lower().startswith("ssl_") for key, _ in query)
        if tls_requested and not has_ssl_hint:
            # asyncmy turns this into ssl={"check_hostname": False}: still TLS,
            # without demanding a CA bundle the panel does not provide.
            query.append(("ssl_check_hostname", "false"))
        return urlunsplit((scheme, parts.netloc, parts.path, "&".join(f"{k}={v}" for k, v in query), parts.fragment))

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
        return gate_value("site_public") and gate_value("allow_anonymous_read")

    @property
    def anonymous_write_allowed(self) -> bool:
        return gate_value("site_public") and gate_value("allow_anonymous_write")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

__all__ = ["BACKEND_DIR", "Settings", "get_settings", "settings"]
