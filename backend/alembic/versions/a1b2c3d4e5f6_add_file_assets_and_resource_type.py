"""add file_assets and resource_type

Revision ID: a1b2c3d4e5f6
Revises: f7cb4b977eab
Create Date: 2026-12-18 15:45:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "f7cb4b977eab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("saved_items") as batch_op:
        batch_op.add_column(
            sa.Column("resource_type", sa.String(length=32), nullable=False, server_default="url")
        )
        batch_op.create_index("ix_saved_items_resource_type", ["resource_type"], unique=False)

    op.create_table(
        "file_assets",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("item_id", sa.String(length=36), nullable=False),
        sa.Column("original_filename", sa.String(length=500), nullable=False),
        sa.Column("file_extension", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=150), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("storage_path", sa.Text(), nullable=False),
        sa.Column("thumbnail_path", sa.Text(), nullable=True),
        sa.Column("original_source_path", sa.Text(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("ocr_applied", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("metadata_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["saved_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("item_id"),
    )
    op.create_index("ix_file_assets_sha256", "file_assets", ["sha256_hash"], unique=False)
    op.create_index("ix_file_assets_ext", "file_assets", ["file_extension"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_file_assets_ext", table_name="file_assets")
    op.drop_index("ix_file_assets_sha256", table_name="file_assets")
    op.drop_table("file_assets")
    with op.batch_alter_table("saved_items") as batch_op:
        batch_op.drop_index("ix_saved_items_resource_type")
        batch_op.drop_column("resource_type")
