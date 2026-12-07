"""Likes - one standing vote per (post, visitor).

Reads and likes are deduplicated the same way (salted IP hash) but on
different clocks: a read is "someone looked at this in the last hour", a like
is "someone thinks this is good".  The like therefore never expires - the
unique constraint on ``(post_id, ip_hash)`` is the whole anti-double-click
mechanism, and pressing again simply reports the existing state.
"""

from __future__ import annotations

import logging

from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.post import Post
from app.models.post_like import PostLike
from app.services.post_service import hash_ip

logger = logging.getLogger("app")


async def liked_by(db: AsyncSession, post_id: int, ip_hash: str) -> bool:
    stmt = select(PostLike.id).where(
        PostLike.post_id == post_id, PostLike.ip_hash == ip_hash
    )
    return (await db.execute(stmt.limit(1))).scalar_one_or_none() is not None


async def add_like(db: AsyncSession, post: Post, client_ip: str, salt: str) -> bool:
    """Record one like. Returns True when the count actually moved.

    The counter is bumped on the ORM object rather than through an ``UPDATE``
    statement: the caller serialises ``post`` into the response right after,
    and a Core update would expire the instance's attributes.
    """
    ip_hash = hash_ip(client_ip or "unknown", salt)
    if await liked_by(db, post.id, ip_hash):
        return False

    db.add(PostLike(post_id=post.id, ip_hash=ip_hash))
    post.like_count = (post.like_count or 0) + 1
    try:
        await db.commit()
    except IntegrityError:
        # Two requests from the same visitor raced past the SELECT above; the
        # unique constraint rejected the second insert.  Not an error.
        await db.rollback()
        return False
    await db.refresh(post)
    return True


async def remove_like(db: AsyncSession, post: Post, client_ip: str, salt: str) -> bool:
    """Undo a like. Returns True when a row was actually removed."""
    ip_hash = hash_ip(client_ip or "unknown", salt)
    result = await db.execute(
        sa_delete(PostLike).where(
            PostLike.post_id == post.id, PostLike.ip_hash == ip_hash
        )
    )
    if not result.rowcount:
        await db.rollback()
        return False
    # Guard against the counter drifting below zero if a row was ever removed
    # outside this code path.
    post.like_count = max(0, (post.like_count or 0) - 1)
    await db.commit()
    await db.refresh(post)
    return True


async def rebuild_counts(db: AsyncSession) -> int:
    """Recompute every ``posts.like_count`` from the detail table.

    Exposed for maintenance: the counter is denormalised, so a manual DELETE
    on ``post_likes`` (or a restored dump that lost the counter) would leave it
    lying.  Returns the number of posts whose value changed.
    """
    rows = (
        await db.execute(
            select(PostLike.post_id, func.count(PostLike.id)).group_by(PostLike.post_id)
        )
    ).all()
    counts = {int(post_id): int(count) for post_id, count in rows}

    changed = 0
    posts = list((await db.execute(select(Post))).scalars())
    for post in posts:
        expected = counts.get(post.id, 0)
        if post.like_count != expected:
            post.like_count = expected
            changed += 1
    if changed:
        await db.commit()
    return changed
