"""Post router - 9 endpoints (5 read-gated, 4 admin)."""

from __future__ import annotations


from fastapi import APIRouter, HTTPException, Query, Request, status

from app.core.config import settings
from app.core.deps import (
    CurrentUser,
    DbSession,
    OptionalUser,
    ReadAccess,
)
from app.models.post import Post
from app.schemas import (
    AdjacentPosts,
    LikeOut,
    Page,
    PageMeta,
    PostCreate,
    PostDetail,
    PostListItem,
    PostUpdate,
    TagOut,
)
from app.services import likes
from app.services import post_service as svc
from app.services.markdown import parse_toc

router = APIRouter(prefix="/posts", tags=["posts"])


def _tag_out(post: Post) -> list[TagOut]:
    return [TagOut(id=t.id, name=t.name, slug=t.slug) for t in post.tags]


def _list_item(post: Post, comments: int = 0) -> PostListItem:
    return PostListItem(
        id=post.id,
        slug=post.slug,
        title=post.title,
        summary=post.summary,
        cover_url=post.cover_url,
        status=post.status,
        is_pinned=post.is_pinned,
        sort_weight=post.sort_weight,
        view_count=post.view_count,
        like_count=post.like_count,
        word_count=post.word_count,
        reading_min=post.reading_min,
        published_at=post.published_at,
        created_at=post.created_at,
        updated_at=post.updated_at,
        tags=_tag_out(post),
        comment_count=comments,
    )


def _detail(post: Post, *, admin: bool = False) -> PostDetail:
    return PostDetail(
        **_list_item(post).model_dump(),
        content_html=post.content_html,
        content_md=post.content_md if admin else None,
        toc=parse_toc(post.toc_json),
    )


@router.get("", response_model=Page[PostListItem], summary="文章列表")
async def list_posts(
    db: DbSession,
    user: OptionalUser,
    _: ReadAccess,
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=50),
    tag: str | None = None,
    q: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
) -> Page[PostListItem]:
    # ``status`` only has an effect for a signed-in author; anonymous readers
    # always get the public feed regardless of what they ask for.
    include_private = user is not None and status_filter is not None
    if include_private and status_filter == "all":
        status_filter = None
    rows, total = await svc.list_posts(
        db,
        page=page,
        size=size,
        tag_slug=tag,
        q=q,
        status_filter=status_filter,
        include_private=include_private,
    )
    counts = await svc.comment_counts(db, [p.id for p in rows])
    return Page(
        items=[_list_item(p, counts.get(p.id, 0)) for p in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


@router.get("/trash", response_model=Page[PostListItem], summary="回收站")
async def trash(
    db: DbSession,
    _: CurrentUser,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> Page[PostListItem]:
    rows, total = await svc.list_posts(db, page=page, size=size, deleted_only=True)
    return Page(
        items=[_list_item(p) for p in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


@router.get("/id/{post_id}", response_model=PostDetail, summary="按 ID 读取（后台编辑）")
async def get_post_by_id(post_id: int, user: CurrentUser, db: DbSession) -> PostDetail:
    post = await svc.get_by_id(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    return _detail(post, admin=True)


@router.get("/{slug}/adjacent", response_model=AdjacentPosts, summary="上一篇 / 下一篇")
async def adjacent(slug: str, db: DbSession, _: ReadAccess) -> AdjacentPosts:
    post = await svc.get_by_slug(db, slug)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    older, newer = await svc.adjacent_posts(db, post)
    return AdjacentPosts(
        prev=_list_item(older) if older else None,
        next=_list_item(newer) if newer else None,
    )


@router.get("/{slug}/related", response_model=list[PostListItem], summary="相关文章")
async def related(slug: str, db: DbSession, _: ReadAccess) -> list[PostListItem]:
    post = await svc.get_by_slug(db, slug)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    posts = await svc.related_posts(db, post)
    return [_list_item(p) for p in posts]


@router.get("/{slug}", response_model=PostDetail, summary="文章详情")
async def get_post(
    slug: str, request: Request, db: DbSession, user: OptionalUser, _: ReadAccess
) -> PostDetail:
    is_author = user is not None
    post = await svc.get_by_slug(db, slug, include_private=is_author)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    # Only count views for posts the public can actually reach.
    if post.status == "published" and post.deleted_at is None:
        client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if not client_ip and request.client:
            client_ip = request.client.host
        await svc.register_view(db, post, client_ip or "unknown", settings.secret_key)
    return _detail(post, admin=is_author)


@router.post("/{slug}/like", response_model=LikeOut, summary="喜欢 / 取消喜欢")
async def toggle_like(
    slug: str, request: Request, db: DbSession, _: ReadAccess
) -> LikeOut:
    """Toggle the current visitor's like on one post.

    A like is keyed on the salted IP hash, the same identity reads use, so an
    anonymous visitor gets one vote per post without ever being asked to sign
    in.  There is no dedupe window: pressing again *removes* the like rather
    than adding a second one.

    Gated on *read* access rather than write: a like is not user-generated
    content that needs moderation, and closing anonymous comments should not
    also close the heart button.
    """
    post = await svc.get_by_slug(db, slug)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if not client_ip and request.client:
        client_ip = request.client.host
    ip = client_ip or "unknown"

    if await likes.liked_by(db, post.id, svc.hash_ip(ip, settings.secret_key)):
        await likes.remove_like(db, post, ip, settings.secret_key)
        liked = False
    else:
        await likes.add_like(db, post, ip, settings.secret_key)
        liked = True
    return LikeOut(liked=liked, like_count=post.like_count)


@router.get("/{slug}/like", response_model=LikeOut, summary="我是否喜欢过这篇")
async def get_like_state(
    slug: str, request: Request, db: DbSession, _: ReadAccess
) -> LikeOut:
    post = await svc.get_by_slug(db, slug)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if not client_ip and request.client:
        client_ip = request.client.host
    liked = await likes.liked_by(db, post.id, svc.hash_ip(client_ip or "unknown", settings.secret_key))
    return LikeOut(liked=liked, like_count=post.like_count)


@router.post("", response_model=PostDetail, status_code=status.HTTP_201_CREATED, summary="新建文章")
async def create_post(payload: PostCreate, user: CurrentUser, db: DbSession) -> PostDetail:
    post = Post(
        title=payload.title.strip(),
        slug="",
        content_md="",
        content_html="",
        author_id=user.id,
        is_pinned=payload.is_pinned,
        sort_weight=payload.sort_weight,
        cover_url=payload.cover_url,
        status=payload.status,
    )
    post.slug = await svc.allocate_slug(db, post.title, payload.slug)
    svc.apply_content(post, payload.content_md, payload.summary)

    if payload.status == "published":
        post.published_at = payload.published_at or svc.now()
    elif payload.status == "scheduled":
        if payload.published_at is None:
            raise HTTPException(status_code=422, detail="定时发布必须提供发布时间")
        post.published_at = payload.published_at
    else:
        post.published_at = payload.published_at

    db.add(post)
    await db.flush()
    await svc.sync_tags(db, post, payload.tags)
    await db.commit()
    await db.refresh(post)
    return _detail(post, admin=True)


@router.put("/{post_id}", response_model=PostDetail, summary="更新文章")
async def update_post(
    post_id: int, payload: PostUpdate, user: CurrentUser, db: DbSession
) -> PostDetail:
    post = await svc.get_by_id(db, post_id)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    post.title = payload.title.strip()
    post.slug = await svc.allocate_slug(db, post.title, payload.slug, exclude_id=post.id)
    post.cover_url = payload.cover_url
    post.is_pinned = payload.is_pinned
    post.sort_weight = payload.sort_weight
    svc.apply_content(post, payload.content_md, payload.summary)

    post.status = payload.status
    if payload.status == "published":
        post.published_at = payload.published_at or post.published_at or svc.now()
    elif payload.status == "scheduled":
        if payload.published_at is None and post.published_at is None:
            raise HTTPException(status_code=422, detail="定时发布必须提供发布时间")
        post.published_at = payload.published_at or post.published_at
    else:
        post.published_at = payload.published_at

    # Only touch associations when the client actually supplied a tags field;
    # omitting it must not wipe existing tags (PostUpdate.tags defaults to None).
    if payload.tags is not None:
        await svc.sync_tags(db, post, payload.tags)
    await db.commit()
    await db.refresh(post)
    return _detail(post, admin=True)


@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除（回收站）")
async def delete_post(
    post_id: int,
    user: CurrentUser,
    db: DbSession,
    permanent: bool = Query(False, description="true = 彻底删除，不可恢复"),
) -> None:
    post = await svc.get_by_id(db, post_id, include_deleted=True)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    if permanent:
        await db.delete(post)
    else:
        post.deleted_at = svc.now()
    await db.commit()


@router.post("/{post_id}/restore", response_model=PostListItem, summary="从回收站恢复")
async def restore_post(post_id: int, user: CurrentUser, db: DbSession) -> PostListItem:
    post = await svc.get_by_id(db, post_id, include_deleted=True)
    if post is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")
    post.deleted_at = None
    await db.commit()
    await db.refresh(post)
    return _list_item(post)
