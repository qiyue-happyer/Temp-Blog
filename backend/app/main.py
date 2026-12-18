"""FastAPI application assembly: middleware, routers, SPA hosting."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1 import (
    analytics,
    auth,
    backup,
    comments,
    drive,
    feed,
    health,
    media,
    posts,
    search,
    site,
    tags,
    tasks,
)
from app.core.config import settings
from app.core.logging import request_id_var, setup_logging
from app.core.ratelimit import client_key, install_rate_limit, limiter
from app.services.gate import GateService
from app.services.markdown import pygments_css

logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(settings.log_level, settings.log_dir)
    # A hosting platform can hand us a read-only or not-yet-mounted disk. Failing
    # to create the upload directories must not take the whole site down: the API
    # and the blog itself still work, only uploads break, and /api/v1/health keeps
    # answering so the platform does not report "the app stopped".
    for label, path in (("media", settings.media_root), ("drive", settings.drive_root)):
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            logger.warning("cannot create %s directory %s: %s", label, path, exc)
    # Admin-editable gate overrides live in site_settings; load them before the
    # first request so the effective access rules match what the UI shows.
    from app.db.session import SessionLocal

    try:
        async with SessionLocal() as session:
            await GateService(session).load()
    except Exception as exc:  # pragma: no cover - DB not ready at boot
        logger.warning("cannot load gate overrides: %s", exc)
    logger.info(
        "startup env=%s public=%s anon_read=%s dist=%s",
        settings.app_env,
        settings.site_public,
        settings.anonymous_read_allowed,
        (settings.frontend_dist / "index.html").exists(),
    )
    yield
    logger.info("shutdown")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # /api/ 的全局兜底限流：按真实客户端 IP 计桶，静态资源与字体不受影响。
        if request.url.path.startswith("/api/"):
            try:
                limiter.hit(client_key(request, "api"), settings.api_rate_limit, "请求过于频繁，请稍后再试")
            except HTTPException as exc:
                return JSONResponse(
                    status_code=exc.status_code,
                    content={"detail": exc.detail, "request_id": None},
                    headers=exc.headers,
                )
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration = (time.perf_counter() - started) * 1000
            path = request.url.path
            if not path.startswith(("/assets/", "/media/")):
                logger.info(
                    "request",
                    extra={
                        "method": request.method,
                        "path": path,
                        "duration_ms": round(duration, 2),
                        "client": request.client.host if request.client else "-",
                    },
                )
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        # 前端产物全部同源（脚本/字体/接口）；样式允许内联是因为 Vue 的 style 绑定
        # 与 Pygments 主题都写成行内 style。图片放行 https/http 以兼容外链封面。
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https: http:; "
            "font-src 'self'; "
            "connect-src 'self'; "
            "media-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'self'",
        )
        return response


class ImmutableStaticFiles(StaticFiles):
    """带内容哈希的前端产物可以长期缓存。

    Vite 产出的文件名里带 hash，内容变了文件名就会变，所以
    `immutable` 是安全的；反之 index.html 绝不能长缓存，否则浏览器会拿着
    旧 HTML 去请求已经被删掉的旧 hash 资源，整站脚本全 404。
    """

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title="Blog API",
        version="1.0.0",
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        lifespan=lifespan,
    )

    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    install_rate_limit(app)

    api_prefix = "/api/v1"
    for module in (auth, posts, tags, comments, media, site, search, health, feed, drive, tasks, backup, analytics):
        app.include_router(module.router, prefix=api_prefix)
    # 网盘管理端点挂在 /api/v1/admin/drive，下载端点在上面的 router 里（公开可达）。
    app.include_router(drive.admin_router, prefix=api_prefix)
    # 访问门禁开关（管理员），同样挂在 /api/v1/admin/ 下。
    app.include_router(site.admin_router, prefix=api_prefix)
    # RSS / Atom / sitemap / robots live at the site root, not under /api/v1.
    app.include_router(feed.public_router)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "detail" in detail:
            detail = detail["detail"]
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": detail, "request_id": request_id_var.get()},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"detail": "请求参数不合法", "errors": exc.errors(), "request_id": request_id_var.get()},
        )

    @app.get("/api/v1/meta/theme.css", include_in_schema=False)
    async def theme_css():
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse(pygments_css(), media_type="text/css")

    # --- media files -------------------------------------------------------
    # check_dir=False keeps StaticFiles from raising when the volume is missing;
    # serving 404 for images is far better than refusing to boot.
    try:
        settings.media_root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:  # pragma: no cover - read-only fs
        logger.warning("cannot create media directory %s: %s", settings.media_root, exc)
    app.mount(
        settings.media_url,
        StaticFiles(directory=str(settings.media_root), check_dir=False),
        name="media",
    )

    # --- SPA hosting -------------------------------------------------------
    dist = settings.frontend_dist
    if dist.exists() and (dist / "index.html").exists():
        assets = dist / "assets"
        if assets.exists():
            app.mount("/assets", ImmutableStaticFiles(directory=str(assets)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str):
            # API / docs / media 的未命中必须回 404，不能落到 index.html ——
            # 否则前端会把一段 HTML 当 JSON 解析，错误信息全变成 parse error。
            reserved = ("api/", "media/", "docs", "redoc", "openapi.json")
            if full_path.startswith(reserved) or full_path in ("api", "media"):
                return JSONResponse(status_code=404, content={"detail": "Not Found"})
            candidate = (dist / full_path).resolve()
            try:
                candidate.relative_to(dist.resolve())
            except ValueError:
                return JSONResponse(status_code=404, content={"detail": "Not Found"})
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            # index.html 一定要每次回源：它里面写着当前 bundle 的 hash，
            # 缓存过的旧 HTML 会指向已经被替换掉的旧资源，页面就变成死页。
            return FileResponse(
                dist / "index.html",
                headers={"Cache-Control": "no-cache, must-revalidate"},
            )
    else:

        @app.get("/", include_in_schema=False)
        async def root():
            return {
                "service": "blog-api",
                "hint": "前端尚未构建：pnpm build 后重试，或访问 Vite dev server。",
                "docs": "/docs" if settings.docs_enabled else None,
            }

    return app


app = create_app()
