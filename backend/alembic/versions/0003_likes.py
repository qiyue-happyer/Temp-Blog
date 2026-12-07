"""0003_likes - post_likes table + posts.like_count

Revision ID: 0003_likes
Revises: 0002_drive
Create Date: 2026-12-07

Two changes in one migration because they only make sense together: the
denormalised counter on ``posts`` is what list endpoints read, and the table is
what makes the counter provable.  ``like_count`` is added with a server default
so existing rows are backfilled by MySQL without a separate UPDATE.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_likes"
down_revision = "0002_drive"
branch_labels = None
depends_on = None

TABLE_KW = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}


def upgrade() -> None:
    op.add_column(
        "posts",
        sa.Column("like_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
    )

    op.create_table(
        "post_likes",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("post_id", sa.BigInteger(), nullable=False),
        sa.Column("ip_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("post_id", "ip_hash", name="uq_post_like"),
        sa.ForeignKeyConstraint(["post_id"], ["posts.id"], ondelete="CASCADE"),
        **TABLE_KW,
    )
    op.create_index("idx_like_post", "post_likes", ["post_id"])
    op.create_index("idx_like_created", "post_likes", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_like_created", table_name="post_likes")
    op.drop_index("idx_like_post", table_name="post_likes")
    op.drop_table("post_likes")
    op.drop_column("posts", "like_count")
