"""post_likes - one row per (post, visitor) like, deduplicated by hashed IP.

The blog has no reader accounts, so a "like" is identified the same way a read
is: a salted hash of the client IP.  Unlike ``page_views`` the row is *kept*
after the dedupe window expires (there is no window), because a like is a
standing opinion rather than a hit: the same visitor pressing again after a
month should not inflate the number.

``Post.like_count`` is the denormalised counter the list endpoints read; this
table is the source of truth used to rebuild it and to answer "did *I* like
this post" for the current visitor.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PostLike(Base):
    __tablename__ = "post_likes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False
    )
    # Salted SHA-256 of the visitor IP - the raw address is never stored.
    ip_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    __table_args__ = (
        # The uniqueness constraint is what makes "press twice" a no-op instead
        # of a race: the second INSERT fails and the endpoint reports the
        # already-liked state.
        UniqueConstraint("post_id", "ip_hash", name="uq_post_like"),
        Index("idx_like_post", "post_id"),
        Index("idx_like_created", "created_at"),
    )
