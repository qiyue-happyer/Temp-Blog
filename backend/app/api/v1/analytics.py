"""Reading statistics for the admin panel.

``page_views`` has been written on every article read since day one, but nothing
ever read it back: the dashboard only counted posts and comments.  This module
turns those rows into the numbers a blogger actually wants — total reads, the
last 30 days, and which articles people open.

Counting is per (post, hashed IP, hour), see
:func:`app.services.post_service.register_view`, so these totals are "reads by
distinct visitors per hour", not raw page loads.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app.core.deps import CurrentUser, DbSession
from app.models.page_view import PageView
from app.models.post import Post
from app.schemas import (
    AnalyticsOverviewOut,
    DailyViewsOut,
    TopPostOut,
)

router = APIRouter(prefix="/admin/analytics", tags=["analytics"])

# 30 days is the widest window the dashboard draws; keep it a constant so the
# query and the chart never disagree.
WINDOW_DAYS = 30


@router.get("/overview", response_model=AnalyticsOverviewOut, summary="阅读统计（管理员）")
async def overview(user: CurrentUser, db: DbSession) -> AnalyticsOverviewOut:
    """Totals plus a per-day series and the most-read articles."""
    del user  # admin-only; identity is not otherwise needed
    # 窗口含今天在内正好 WINDOW_DAYS 天：today 往前推 29 天，而不是 30 天，
    # 否则曲线会多出一根点、日均也会被摊薄。
    today = date.today()
    first_day = today - timedelta(days=WINDOW_DAYS - 1)
    since = datetime.combine(first_day, time.min)

    total_views = (await db.execute(select(func.count(PageView.id)))).scalar_one() or 0
    # posts.view_count is the running total kept by register_view; summing it is
    # cheaper than counting rows and survives old rows being pruned.
    total_reads = (
        await db.execute(select(func.coalesce(func.sum(Post.view_count), 0)))
    ).scalar_one() or 0

    recent_views = (
        await db.execute(
            select(func.count(PageView.id)).where(PageView.created_at >= since)
        )
    ).scalar_one() or 0

    # 窗口内的按天曲线。GROUP BY 用 date() 而不是 DATE(created_at) 的字符串，
    # 这样 MySQL 与 SQLite（测试用）都能跑。
    day_col = func.date(PageView.created_at)
    rows = (
        await db.execute(
            select(day_col.label("day"), func.count(PageView.id))
            .where(PageView.created_at >= since)
            .group_by(day_col)
            .order_by(day_col)
        )
    ).all()
    seen = {str(day): int(count) for day, count in rows}
    # 补零：没有访问的那天也要有点，否则折线会把两周压成一段直线。
    series = [
        DailyViewsOut(
            day=(first_day + timedelta(days=offset)),
            views=seen.get((first_day + timedelta(days=offset)).isoformat(), 0),
        )
        for offset in range(WINDOW_DAYS)
    ]

    top_rows = (
        await db.execute(
            select(Post.id, Post.title, Post.slug, Post.view_count)
            .where(Post.deleted_at.is_(None), Post.view_count > 0)
            .order_by(Post.view_count.desc())
            .limit(5)
        )
    ).all()
    top = [
        TopPostOut(id=row[0], title=row[1], slug=row[2], views=int(row[3] or 0))
        for row in top_rows
    ]

    published = (
        await db.execute(
            select(func.count(Post.id)).where(
                Post.deleted_at.is_(None), Post.status == "published"
            )
        )
    ).scalar_one() or 0

    return AnalyticsOverviewOut(
        total_reads=int(total_reads),
        total_views=int(total_views),
        recent_views=int(recent_views),
        published_posts=int(published),
        window_days=WINDOW_DAYS,
        series=series,
        top_posts=top,
    )
