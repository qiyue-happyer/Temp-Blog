"""Authentication router - single administrator, JWT + rotating refresh cookie."""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import select

from app.core.config import settings
from app.core.deps import ACCESS_COOKIE, REFRESH_COOKIE, CurrentUser, DbSession
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core import token_store
from app.core.ratelimit import rate_limit_login
from app.models.user import User
from app.schemas import LoginRequest, PasswordChange, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("app.auth")

MAX_FAILED = 5
LOCK_MINUTES = 15

# 用户名不存在时也拿它走一遍完整的 Argon2 校验：一份合法的哈希，耗时与真实
# 用户一致，避免通过响应时间枚举账号（旧的手写假哈希格式不合法，会立即返回）。
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def _set_auth_cookies(response: Response, access: str, refresh: str) -> None:
    max_age_access = settings.access_token_minutes * 60
    max_age_refresh = settings.refresh_token_days * 86400
    common = {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    if settings.cookie_domain:
        common["domain"] = settings.cookie_domain
    response.set_cookie(ACCESS_COOKIE, access, max_age=max_age_access, **common)
    response.set_cookie(
        REFRESH_COOKIE,
        refresh,
        max_age=max_age_refresh,
        path="/api/v1/auth",
        **{k: v for k, v in common.items() if k != "path"},
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")


@router.post("/login", response_model=TokenResponse, summary="管理员登录")
async def login(payload: LoginRequest, request: Request, response: Response, db: DbSession) -> TokenResponse:
    rate_limit_login(request)

    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()

    # 未知用户也跑一遍同等开销的 Argon2 校验，避免用响应时间枚举用户名。
    if user is None:
        verify_password(payload.password, _DUMMY_HASH)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")

    now = datetime.now()
    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"账号已锁定，请 {remaining} 分钟后重试",
        )

    valid, needs_rehash = verify_password(payload.password, user.password_hash)
    if not valid:
        user.failed_count += 1
        detail = "用户名或密码错误"
        if user.failed_count >= MAX_FAILED:
            user.locked_until = now + timedelta(minutes=LOCK_MINUTES)
            user.failed_count = 0
            detail = f"连续失败 {MAX_FAILED} 次，账号已锁定 {LOCK_MINUTES} 分钟"
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已停用")

    if needs_rehash:
        user.password_hash = hash_password(payload.password)
    user.failed_count = 0
    user.locked_until = None
    user.last_login_at = now
    await db.commit()

    access, expires_in = create_access_token(user.id, user.username)
    refresh, jti, _ = create_refresh_token(user.id)
    token_store.register(user.id, jti)
    _set_auth_cookies(response, access, refresh)
    logger.info("login ok user=%s ip=%s", user.username, request.client.host if request.client else "-")

    return TokenResponse(
        access_token=access,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse, summary="刷新访问令牌（轮换 refresh）")
async def refresh_token(request: Request, response: Response, db: DbSession) -> TokenResponse:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少刷新令牌")

    payload = decode_token(token, "refresh")
    if not payload:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌无效或已过期")

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌无效") from exc

    jti = str(payload.get("jti", ""))
    if not token_store.is_valid(user_id, jti):
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="刷新令牌已失效，请重新登录")

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号不可用")

    access, expires_in = create_access_token(user.id, user.username)
    new_refresh, new_jti, _ = create_refresh_token(user.id)
    token_store.register(user.id, new_jti)
    _set_auth_cookies(response, access, new_refresh)

    return TokenResponse(
        access_token=access,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="退出登录")
async def logout(request: Request, response: Response, db: DbSession) -> Response:
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        payload = decode_token(token, "refresh")
        if payload:
            try:
                token_store.revoke(int(payload["sub"]), str(payload.get("jti", "")))
            except (KeyError, TypeError, ValueError):
                pass
    _clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut, summary="当前登录用户")
async def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, summary="修改密码")
async def change_password(payload: PasswordChange, user: CurrentUser, db: DbSession) -> Response:
    valid, _ = verify_password(payload.old_password, user.password_hash)
    if not valid:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="原密码不正确")
    if payload.old_password == payload.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="新密码不能与原密码相同")

    user.password_hash = hash_password(payload.new_password)
    await db.commit()
    # 改密后旧会话必须失效，强制重新登录。
    token_store.revoke(user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
