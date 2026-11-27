"""Comment router - public thread + admin moderation (6 endpoints)."""

from __future__ import annotations

from html import escape

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func, select

from app.core.deps import (
    CurrentUser,
    DbSession,
    OptionalUser,
    WriteAccess,
    require_read_access,
    require_write_access,
)
from app.core.ratelimit import rate_limit_comment
from app.models.comment import Comment
from app.models.post import Post
from app.schemas import (
    CommentAdminOut,
    CommentBulk,
    CommentCreate,
    CommentOut,
    CommentStatusUpdate,
    Page,
    PageMeta,
)

router = APIRouter(tags=["comments"])


def _public_out(comment: Comment) -> CommentOut:
    return CommentOut(
        id=comment.id,
        post_id=comment.post_id,
        parent_id=comment.parent_id,
        author_name=comment.author_name,
        website=comment.website,
        content=escape(comment.content).replace("\n", "<br>"),
        status=comment.status,
        created_at=comment.created_at,
    )


def _build_tree(rows: list[Comment]) -> list[CommentOut]:
    nodes = {c.id: _public_out(c) for c in rows}
    roots: list[CommentOut] = []
    for comment in rows:
        node = nodes[comment.id]
        parent = nodes.get(comment.parent_id) if comment.parent_id else None
        if parent is None:
            roots.append(node)
        else:
            parent.replies.append(node)
    return roots


def _admin_out(comment: Comment, post: Post | None) -> CommentAdminOut:
    return CommentAdminOut(
        id=comment.id,
        post_id=comment.post_id,
        parent_id=comment.parent_id,
        author_name=comment.author_name,
        website=comment.website,
        content=comment.content,
        status=comment.status,
        created_at=comment.created_at,
        email=comment.email,
        ip=comment.ip,
        user_agent=comment.user_agent,
        post_title=post.title if post else None,
        post_slug=post.slug if post else None,
    )


@router.get("/comments", response_model=list[CommentOut], summary="文章评论树")
async def list_comments(
    db: DbSession,
    user: OptionalUser,
    post_id: int = Query(..., ge=1),
) -> list[CommentOut]:
    # 已登录后台可看全部；匿名只能看 approved。
    await require_read_access(user)
    stmt = select(Comment).where(Comment.post_id == post_id)
    if user is None:
        stmt = stmt.where(Comment.status == "approved")
    else:
        stmt = stmt.where(Comment.status.in_(("approved", "pending")))
    stmt = stmt.order_by(Comment.created_at.asc())
    rows = list((await db.execute(stmt)).scalars())
    return _build_tree(rows)


@router.post("/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED, summary="提交评论")
async def create_comment(
    payload: CommentCreate, request: Request, db: DbSession, user: OptionalUser
) -> CommentOut:
    await require_write_access(user)
    rate_limit_comment(request)

    post = await db.get(Post, payload.post_id)
    if post is None or post.deleted_at is not None or post.status != "published":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="文章不存在")

    if payload.parent_id is not None:
        parent = await db.get(Comment, payload.parent_id)
        if parent is None or parent.post_id != payload.post_id:
            raise HTTPException(status_code=400, detail="回复的评论不存在")
        # 两级结构：回复二级评论时挂到它的顶级父节点上。
        if parent.parent_id is not None:
            payload.parent_id = parent.parent_id

    client_ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if not client_ip and request.client:
        client_ip = request.client.host

    comment = Comment(
        post_id=payload.post_id,
        parent_id=payload.parent_id,
        author_name=payload.author_name.strip(),
        email=(payload.email or "").strip() or None,
        website=(payload.website or "").strip() or None,
        content=payload.content.strip(),
        status="pending",
        ip=client_ip,
        user_agent=(request.headers.get("user-agent") or "")[:500] or None,
    )
    db.add(comment)
    await db.commit()
    await db.refresh(comment)

    out = _public_out(comment)
    out.content = escape(comment.content).replace("\n", "<br>")
    return out


@router.get("/admin/comments", response_model=Page[CommentAdminOut], summary="评论管理列表")
async def admin_list(
    db: DbSession,
    _: CurrentUser,
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    post_id: int | None = None,
) -> Page[CommentAdminOut]:
    stmt = select(Comment)
    count_stmt = select(func.count(Comment.id))
    if status_filter in {"pending", "approved", "spam"}:
        stmt = stmt.where(Comment.status == status_filter)
        count_stmt = count_stmt.where(Comment.status == status_filter)
    if post_id:
        stmt = stmt.where(Comment.post_id == post_id)
        count_stmt = count_stmt.where(Comment.post_id == post_id)

    total = (await db.execute(count_stmt)).scalar_one()
    stmt = stmt.order_by(Comment.created_at.desc()).offset((page - 1) * size).limit(size)
    rows = list((await db.execute(stmt)).scalars())

    post_ids = {c.post_id for c in rows}
    posts: dict[int, Post] = {}
    if post_ids:
        result = await db.execute(select(Post).where(Post.id.in_(post_ids)))
        posts = {p.id: p for p in result.scalars()}

    return Page(
        items=[_admin_out(c, posts.get(c.post_id)) for c in rows],
        meta=PageMeta(page=page, size=size, total=total, pages=max(1, -(-total // size))),
    )


@router.patch("/admin/comments/{comment_id}", response_model=CommentAdminOut, summary="修改评论状态")
async def update_status(
    comment_id: int, payload: CommentStatusUpdate, user: CurrentUser, db: DbSession
) -> CommentAdminOut:
    comment = await db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="评论不存在")
    comment.status = payload.status
    await db.commit()
    await db.refresh(comment)
    post = await db.get(Post, comment.post_id)
    return _admin_out(comment, post)


@router.delete("/admin/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除评论")
async def delete_comment(comment_id: int, user: CurrentUser, db: DbSession) -> None:
    comment = await db.get(Comment, comment_id)
    if comment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="评论不存在")
    await db.delete(comment)
    await db.commit()


@router.post("/admin/comments/bulk", response_model=dict, summary="批量操作评论")
async def bulk_comments(payload: CommentBulk, user: CurrentUser, db: DbSession) -> dict:
    result = await db.execute(select(Comment).where(Comment.id.in_(payload.ids)))
    rows = list(result.scalars())
    if not rows:
        return {"affected": 0}

    if payload.action == "delete":
        for comment in rows:
            await db.delete(comment)
    else:
        mapping = {"approve": "approved", "pending": "pending", "spam": "spam"}
        new_status = mapping[payload.action]
        for comment in rows:
            comment.status = new_status
    await db.commit()
    return {"affected": len(rows)}
