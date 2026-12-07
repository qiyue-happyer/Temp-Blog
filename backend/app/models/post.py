"""posts - Markdown source + rendered HTML + SEO fields."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.tag import Tag

POST_STATUSES = ("draft", "scheduled", "published")


class Post(Base):
    __tablename__ = "posts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(500), default=None)
    content_md: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False, default="")
    content_html: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False, default="")
    toc_json: Mapped[str | None] = mapped_column(Text, default=None)
    cover_url: Mapped[str | None] = mapped_column(String(500), default=None)
    status: Mapped[str] = mapped_column(
        Enum(*POST_STATUSES, name="post_status"), nullable=False, default="draft"
    )
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sort_weight: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    view_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # 喜欢数：post_likes 的物化计数。列表接口只读这一列，避免每条列表都
    # 对明细表做一次 count(*)；唯一约束保证同一访客只能投一次。
    like_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reading_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    author_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=False
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    tags: Mapped[list[Tag]] = relationship(
        secondary="post_tags", back_populates="posts", lazy="selectin"
    )
    comments: Mapped[list[Comment]] = relationship(
        back_populates="post", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_status_published", "status", "published_at"),
        Index("idx_created", "created_at"),
        Index("idx_deleted", "deleted_at"),
        Index("idx_pinned_weight", "is_pinned", "sort_weight", "published_at"),
    )
