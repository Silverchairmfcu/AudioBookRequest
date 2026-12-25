"""add book detail cache

Revision ID: c7d8e9f0a1b2
Revises: b8f3a1c9d2e4
Create Date: 2026-12-25 21:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7d8e9f0a1b2"
down_revision: str | None = "b8f3a1c9d2e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bookdetail",
        sa.Column("asin", sa.VARCHAR(), nullable=False),
        sa.Column("summary", sa.TEXT(), nullable=True),
        sa.Column("series", sa.JSON(), nullable=True),
        sa.Column("categories", sa.JSON(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("asin"),
    )


def downgrade() -> None:
    op.drop_table("bookdetail")
