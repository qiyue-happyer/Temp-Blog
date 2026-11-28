"""netdisk - drive_files table

Revision ID: 0002_drive
Revises: 0001_initial
Create Date: 2026-11-27
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_drive"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

TABLE_KW = {
    "mysql_engine": "InnoDB",
    "mysql_charset": "utf8mb4",
    "mysql_collate": "utf8mb4_0900_ai_ci",
}


def upgrade() -> None:
    op.create_table(
        "drive_files",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("stored_path", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(120), nullable=False),
        sa.Column("ext", sa.String(24), nullable=False, server_default=""),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("download_count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("remark", sa.String(255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
        **TABLE_KW,
    )
    op.create_index("idx_drive_public", "drive_files", ["is_public"])
    op.create_index("idx_drive_created", "drive_files", ["created_at"])
    op.create_index("idx_drive_sha", "drive_files", ["sha256"])


def downgrade() -> None:
    op.drop_index("idx_drive_sha", table_name="drive_files")
    op.drop_index("idx_drive_created", table_name="drive_files")
    op.drop_index("idx_drive_public", table_name="drive_files")
    op.drop_table("drive_files")
