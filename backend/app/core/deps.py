"""FastAPI dependencies: DB session, current user, read gate."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import gate_value
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"


def _token_from_request(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        token = header[7:].strip()
        if token:
            return token
    return request.cookies.get(ACCESS_COOKIE)


async def get_current_user_optional(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User | None:
    token = _token_from_request(request)
    if not token:
        return None
    payload = decode_token(token, "access")
    if not payload:
        return None
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        return None
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user


async def get_current_user(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="需要登录",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def require_read_access(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User | None:
    """L2/L3 gate for every read endpoint marked 公开* (第 4 章).

    Private deployment (``SITE_PUBLIC=false``) always answers 401 for anonymous
    callers, no matter what ``ALLOW_ANONYMOUS_READ`` says - the site switch wins.
    """
    if user is not None:
        return user
    if gate_value("site_public") and gate_value("allow_anonymous_read"):
        return None
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="站点未公开，请先登录",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def require_write_access(
    user: Annotated[User | None, Depends(get_current_user_optional)],
) -> User | None:
    if user is not None:
        return user
    if gate_value("site_public") and gate_value("allow_anonymous_write"):
        return None
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="需要登录")


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]
ReadAccess = Annotated[User | None, Depends(require_read_access)]
WriteAccess = Annotated[User | None, Depends(require_write_access)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


async def is_slug_taken(db: AsyncSession, slug: str, exclude_id: int | None = None) -> bool:
    from app.models.post import Post

    query = select(Post.id).where(Post.slug == slug)
    if exclude_id is not None:
        query = query.where(Post.id != exclude_id)
    result = await db.execute(query.limit(1))
    return result.scalar_one_or_none() is not None
