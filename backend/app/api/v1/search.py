"""Search router - FULLTEXT ngram with snippet highlighting."""

from __future__ import annotations

import re
import time
from datetime import datetime

from fastapi import APIRouter, Query

from app.core.deps import DbSession, ReadAccess
from app.schemas import SearchHit, SearchResponse, TagOut
from app.services import post_service as svc

router = APIRouter(tags=["search"])


def highlight(text: str, term: str) -> str:
    """Wrap every case-insensitive occurrence in <mark>. Input is plain text."""
    value = (text or "").strip()
    needle = (term or "").strip()
    if not needle:
        return value
    pattern = re.compile(re.escape(needle), re.IGNORECASE)
    return pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", value)


@router.get("/search", response_model=SearchResponse, summary="全文搜索")
async def search(
    db: DbSession,
    _: ReadAccess,
    q: str = Query("", max_length=100),
    tag: str | None = None,
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    limit: int = Query(30, ge=1, le=100),
) -> SearchResponse:
    started = time.perf_counter()
    term = q.strip()
    if not term:
        return SearchResponse(q="", total=0, items=[], took_ms=0)

    rows = await svc.fulltext_search(
        db, term, tag_slug=tag, date_from=date_from, date_to=date_to, limit=limit
    )
    items = [
        SearchHit(
            id=post.id,
            slug=post.slug,
            title=post.title,
            snippet=highlight(svc.snippet_for(post, term), term),
            published_at=post.published_at or post.created_at,
            tags=[TagOut(id=t.id, name=t.name, slug=t.slug) for t in post.tags],
            score=round(score, 4),
        )
        for post, score in rows
    ]
    took = int((time.perf_counter() - started) * 1000)
    return SearchResponse(q=term, total=len(items), items=items, took_ms=took)
