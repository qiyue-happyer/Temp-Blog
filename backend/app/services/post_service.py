"""Post domain service: query building, slug allocation, view counting."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import Any
from collections.abc import Sequence

from sqlalchemy import Select, and_, delete, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.comment import Comment
from app.models.page_view import PageView
from app.models.post import Post
from app.models.tag import PostTag, Tag
from app.services.markdown import (
    auto_summary,
    count_words,
    parse_toc,
    reading_minutes,
    render_markdown,
    toc_to_json,
)
from app.services.slug import slugify

PUBLIC_STATUS = "published"


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def live_filter() -> Any:
    """A post is publicly visible when published, not soft-deleted and its
    scheduled time has arrived (定时发布用查询判断，见 5.2)."""
    return and_(
        Post.status == PUBLIC_STATUS,
        Post.deleted_at.is_(None),
        or_(Post.published_at.is_(None), Post.published_at <= now()),
    )


def base_query(include_deleted: bool = False) -> Select:
    stmt = select(Post).options(selectinload(Post.tags))
    if not include_deleted:
        stmt = stmt.where(Post.deleted_at.is_(None))
    return stmt


async def ensure_tags(db: AsyncSession, names: Sequence[str]) -> list[Tag]:
    cleaned: list[str] = []
    for raw in names:
        name = (raw or "").strip()
        if name and name not in cleaned:
            cleaned.append(name[:50])
    if not cleaned:
        return []

    result = await db.execute(select(Tag).where(Tag.name.in_(cleaned)))
    existing = {tag.name: tag for tag in result.scalars()}

    tags: list[Tag] = []
    for name in cleaned:
        tag = existing.get(name)
        if tag is None:
            tag = Tag(name=name, slug=await _free_tag_slug(db, slugify(name, "tag")))
            db.add(tag)
            await db.flush()
        tags.append(tag)
    return tags


async def _free_tag_slug(db: AsyncSession, base: str) -> str:
    candidate = base
    n = 2
    while True:
        found = await db.execute(select(Tag.id).where(Tag.slug == candidate).limit(1))
        if found.scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{n}"
        n += 1


async def allocate_slug(db: AsyncSession, title: str, desired: str | None, exclude_id: int | None = None) -> str:
    base = slugify((desired or "").strip() or title, "post")
    candidate = base
    n = 2
    while True:
        query = select(Post.id).where(Post.slug == candidate)
        if exclude_id is not None:
            query = query.where(Post.id != exclude_id)
        found = await db.execute(query.limit(1))
        if found.scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{n}"
        n += 1


def apply_content(post: Post, content_md: str, summary: str | None) -> None:
    html, toc = render_markdown(content_md)
    post.content_md = content_md
    post.content_html = html
    post.toc_json = toc_to_json(toc)
    post.word_count = count_words(content_md)
    post.reading_min = reading_minutes(post.word_count)
    post.summary = (summary or "").strip() or auto_summary(content_md)


async def sync_tags(db: AsyncSession, post: Post, names: Sequence[str]) -> None:
    tags = await ensure_tags(db, names)
    await db.execute(delete(PostTag).where(PostTag.post_id == post.id))
    for tag in tags:
        db.add(PostTag(post_id=post.id, tag_id=tag.id))
    await db.flush()


async def list_posts(
    db: AsyncSession,
    *,
    page: int = 1,
    size: int = 10,
    tag_slug: str | None = None,
    q: str | None = None,
    status_filter: str | None = None,
    include_private: bool = False,
    deleted_only: bool = False,
) -> tuple[list[Post], int]:
    # 列表和计数必须使用完全相同的过滤条件，否则会出现
    # 「表格里 2 行、标题却写共 1 篇」这种前后不一致。
    # 所以这里只维护一份 filters，stmt 和 count_stmt 共用。
    filters: list[Any] = []

    if deleted_only:
        # 回收站
        filters.append(Post.deleted_at.is_not(None))
    elif include_private:
        # 管理员列表：包含草稿/定时，但不含回收站里的文章
        # （回收站有单独的列表页 /admin/posts/trash）
        filters.append(Post.deleted_at.is_(None))
    else:
        # 公开列表：只显示已发布、已到发布时间、且未删除的
        filters.append(live_filter())

    if status_filter and include_private:
        filters.append(Post.status == status_filter)

    if tag_slug:
        tag_subq = select(PostTag.post_id).join(Tag, Tag.id == PostTag.tag_id).where(Tag.slug == tag_slug)
        filters.append(Post.id.in_(tag_subq))

    if q:
        like = f"%{q}%"
        filters.append(or_(Post.title.like(like), Post.summary.like(like)))

    stmt = base_query(include_deleted=deleted_only)
    for clause in filters:
        stmt = stmt.where(clause)

    count_stmt = select(func.count(Post.id)).select_from(Post)
    for clause in filters:
        count_stmt = count_stmt.where(clause)

    total = (await db.execute(count_stmt)).scalar_one()

    # MySQL sorts NULL as the lowest value, so a plain DESC already puts
    # unpublished (NULL published_at) rows last; NULLS LAST is not valid syntax.
    stmt = (
        stmt.order_by(Post.is_pinned.desc(), Post.sort_weight.desc(), Post.published_at.desc(), Post.id.desc())
        .offset((page - 1) * size)
        .limit(size)
    )
    rows = list((await db.execute(stmt)).scalars().unique())
    return rows, total


async def get_by_slug(db: AsyncSession, slug: str, *, include_private: bool = False) -> Post | None:
    stmt = base_query(include_deleted=False).where(Post.slug == slug)
    if not include_private:
        stmt = stmt.where(live_filter())
    result = await db.execute(stmt.limit(1))
    return result.scalars().first()


async def get_by_id(db: AsyncSession, post_id: int, *, include_deleted: bool = False) -> Post | None:
    stmt = base_query(include_deleted=include_deleted).where(Post.id == post_id)
    result = await db.execute(stmt.limit(1))
    return result.scalars().first()


async def comment_counts(db: AsyncSession, post_ids: Sequence[int]) -> dict[int, int]:
    if not post_ids:
        return {}
    stmt = (
        select(Comment.post_id, func.count(Comment.id))
        .where(Comment.post_id.in_(post_ids), Comment.status == "approved")
        .group_by(Comment.post_id)
    )
    return {pid: cnt for pid, cnt in (await db.execute(stmt)).all()}


async def adjacent_posts(db: AsyncSession, post: Post) -> tuple[Post | None, Post | None]:
    """prev = older, next = newer (published timeline order)."""
    anchor = post.published_at or post.created_at
    older = await db.execute(
        base_query()
        .where(live_filter(), Post.id != post.id, func.coalesce(Post.published_at, Post.created_at) < anchor)
        .order_by(func.coalesce(Post.published_at, Post.created_at).desc())
        .limit(1)
    )
    newer = await db.execute(
        base_query()
        .where(live_filter(), Post.id != post.id, func.coalesce(Post.published_at, Post.created_at) > anchor)
        .order_by(func.coalesce(Post.published_at, Post.created_at).asc())
        .limit(1)
    )
    return older.scalars().first(), newer.scalars().first()


async def related_posts(db: AsyncSession, post: Post, limit: int = 3) -> list[Post]:
    tag_ids = [tag.id for tag in post.tags]
    if not tag_ids:
        return []
    score = func.count(PostTag.tag_id).label("shared")
    stmt = (
        select(Post, score)
        .join(PostTag, PostTag.post_id == Post.id)
        .where(PostTag.tag_id.in_(tag_ids), Post.id != post.id, live_filter())
        .group_by(Post.id)
        .order_by(score.desc(), Post.published_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    return [row[0] for row in rows]


def hash_ip(ip: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}|{ip}".encode()).hexdigest()


async def register_view(db: AsyncSession, post: Post, client_ip: str, salt: str) -> bool:
    """Count one view per IP per post per hour. Returns True if counted."""
    ip_hash = hash_ip(client_ip or "unknown", salt)
    cutoff = now() - timedelta(hours=1)
    recent = await db.execute(
        select(PageView.id)
        .where(
            PageView.post_id == post.id,
            PageView.ip_hash == ip_hash,
            PageView.created_at >= cutoff,
        )
        .limit(1)
    )
    if recent.scalar_one_or_none() is not None:
        return False

    db.add(PageView(post_id=post.id, ip_hash=ip_hash, created_at=now()))
    # Bump through the ORM object: an ORM ``update()`` statement expires the
    # instance's attributes and the caller reads them right afterwards.
    post.view_count = (post.view_count or 0) + 1
    await db.commit()
    # ``updated_at`` is a server-side ON UPDATE column, so the flush expires it;
    # reload the row now that we are still inside the request's greenlet.
    await db.refresh(post)
    return True


async def fulltext_search(
    db: AsyncSession,
    q: str,
    *,
    tag_slug: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    limit: int = 30,
) -> list[tuple[Post, float]]:
    """MySQL FULLTEXT(ngram) with a LIKE fallback for 1-char or punctuation queries."""
    term = (q or "").strip()
    if not term:
        return []

    conditions = [live_filter()]
    if tag_slug:
        tag_subq = select(PostTag.post_id).join(Tag, Tag.id == PostTag.tag_id).where(Tag.slug == tag_slug)
        conditions.append(Post.id.in_(tag_subq))
    if date_from:
        conditions.append(func.coalesce(Post.published_at, Post.created_at) >= date_from)
    if date_to:
        conditions.append(func.coalesce(Post.published_at, Post.created_at) <= date_to)

    use_fulltext = len(term) >= 2 and any(ch.isalnum() for ch in term)
    if use_fulltext:
        # SQLAlchemy has no dialect-neutral MATCH ... AGAINST comparator, so the
        # predicate and the relevance score are both raw SQL fragments.
        match_sql = "MATCH (posts.title, posts.summary, posts.content_md) AGAINST (:kw IN NATURAL LANGUAGE MODE)"
        match_expr = text(match_sql)
        score = text(f"{match_sql} AS score")
        stmt = select(Post).add_columns(score).where(*conditions, match_expr).params(kw=term)
        stmt = stmt.order_by(text("score DESC"), Post.published_at.desc()).limit(limit)
        try:
            rows = (await db.execute(stmt)).all()
            return [(row[0], float(row[1] or 0)) for row in rows]
        except Exception:  # pragma: no cover - fall back rather than 500
            await db.rollback()

    like = f"%{term}%"
    stmt = (
        select(Post)
        .where(*conditions, or_(Post.title.like(like), Post.summary.like(like), Post.content_md.like(like)))
        .order_by(Post.published_at.desc())
        .limit(limit)
    )
    rows = list((await db.execute(stmt)).scalars().unique())
    return [(row, 0.0) for row in rows]


def snippet_for(post: Post, q: str, width: int = 120) -> str:
    term = (q or "").strip()
    source = post.summary or ""
    if term and term.lower() not in source.lower():
        body = (post.content_md or "").replace("\n", " ")
        idx = body.lower().find(term.lower())
        if idx >= 0:
            start = max(0, idx - width // 3)
            source = body[start : start + width]
    if not source:
        source = (post.content_md or "")[:width]
    return source.strip()


async def archive_groups(db: AsyncSession) -> list[dict[str, Any]]:
    dt = func.coalesce(Post.published_at, Post.created_at)
    stmt = (
        select(
            func.year(dt).label("y"),
            func.month(dt).label("m"),
            func.count(Post.id).label("c"),
        )
        .where(live_filter())
        .group_by("y", "m")
        .order_by(text("y DESC"), text("m DESC"))
    )
    rows = (await db.execute(stmt)).all()

    years: dict[int, dict[str, Any]] = {}
    for year, month, count in rows:
        bucket = years.setdefault(int(year), {"year": int(year), "count": 0, "months": []})
        bucket["months"].append({"month": int(month), "count": int(count)})
        bucket["count"] += int(count)
    return list(years.values())


async def posts_by_ids(db: AsyncSession, ids: Sequence[int]) -> list[Post]:
    if not ids:
        return []
    stmt = base_query().where(Post.id.in_(ids))
    return list((await db.execute(stmt)).scalars().unique())


def toc_of(post: Post) -> list[dict]:
    return parse_toc(post.toc_json)
