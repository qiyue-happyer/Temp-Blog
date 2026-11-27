"""Tag router - list/create/update/delete/merge."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select

from app.core.deps import CurrentUser, DbSession, ReadAccess
from app.models.post import Post
from app.models.tag import PostTag, Tag
from app.schemas import TagCreate, TagMerge, TagOut, TagUpdate
from app.services.slug import slugify

router = APIRouter(prefix="/tags", tags=["tags"])


async def _tag_counts(db: DbSession) -> dict[int, int]:
    stmt = (
        select(PostTag.tag_id, func.count(PostTag.post_id))
        .join(Post, Post.id == PostTag.post_id)
        .where(Post.status == "published", Post.deleted_at.is_(None))
        .group_by(PostTag.tag_id)
    )
    return {tid: int(cnt) for tid, cnt in (await db.execute(stmt)).all()}


async def _unique_slug(db: DbSession, base: str, exclude_id: int | None = None) -> str:
    candidate, n = base, 2
    while True:
        query = select(Tag.id).where(Tag.slug == candidate)
        if exclude_id is not None:
            query = query.where(Tag.id != exclude_id)
        if (await db.execute(query.limit(1))).scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{n}"
        n += 1


@router.get("", response_model=list[TagOut], summary="全部标签（含文章数）")
async def list_tags(db: DbSession, _: ReadAccess) -> list[TagOut]:
    rows = list((await db.execute(select(Tag).order_by(Tag.name))).scalars())
    counts = await _tag_counts(db)
    return [
        TagOut(id=t.id, name=t.name, slug=t.slug, post_count=counts.get(t.id, 0))
        for t in rows
    ]


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED, summary="新建标签")
async def create_tag(payload: TagCreate, user: CurrentUser, db: DbSession) -> TagOut:
    exists = await db.execute(select(Tag).where(Tag.name == payload.name.strip()))
    if exists.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="标签已存在")
    slug = await _unique_slug(db, slugify(payload.slug or payload.name, "tag"))
    tag = Tag(name=payload.name.strip(), slug=slug)
    db.add(tag)
    await db.commit()
    await db.refresh(tag)
    return TagOut(id=tag.id, name=tag.name, slug=tag.slug, post_count=0)


@router.put("/{tag_id}", response_model=TagOut, summary="重命名标签")
async def update_tag(tag_id: int, payload: TagUpdate, user: CurrentUser, db: DbSession) -> TagOut:
    tag = await db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="标签不存在")
    clash = await db.execute(select(Tag.id).where(Tag.name == payload.name.strip(), Tag.id != tag_id))
    if clash.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="标签名已存在")
    tag.name = payload.name.strip()
    if payload.slug:
        tag.slug = await _unique_slug(db, slugify(payload.slug, "tag"), exclude_id=tag_id)
    await db.commit()
    counts = await _tag_counts(db)
    return TagOut(id=tag.id, name=tag.name, slug=tag.slug, post_count=counts.get(tag.id, 0))


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除标签")
async def delete_tag(tag_id: int, user: CurrentUser, db: DbSession) -> None:
    tag = await db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="标签不存在")
    await db.execute(sa_delete(PostTag).where(PostTag.tag_id == tag_id))
    await db.delete(tag)
    await db.commit()


@router.post("/merge", response_model=TagOut, summary="合并标签")
async def merge_tags(payload: TagMerge, user: CurrentUser, db: DbSession) -> TagOut:
    if payload.from_id == payload.to_id:
        raise HTTPException(status_code=400, detail="源标签与目标标签不能相同")
    source = await db.get(Tag, payload.from_id)
    target = await db.get(Tag, payload.to_id)
    if source is None or target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="标签不存在")

    rows = await db.execute(select(PostTag).where(PostTag.tag_id == source.id))
    moved = list(rows.scalars())
    for link in moved:
        duplicate = await db.execute(
            select(PostTag).where(PostTag.post_id == link.post_id, PostTag.tag_id == target.id)
        )
        if duplicate.scalar_one_or_none() is None:
            db.add(PostTag(post_id=link.post_id, tag_id=target.id))
        await db.delete(link)
    await db.flush()
    await db.delete(source)
    await db.commit()
    counts = await _tag_counts(db)
    return TagOut(id=target.id, name=target.name, slug=target.slug, post_count=counts.get(target.id, 0))
