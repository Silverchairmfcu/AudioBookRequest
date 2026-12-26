"""add audiobook release_notified

Revision ID: d4e8b1c2a9f3
Revises: a3f7c2e91b0d
Create Date: 2026-12-26 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d4e8b1c2a9f3"
down_revision: str | None = "a3f7c2e91b0d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("audiobook", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "release_notified",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )
    op.execute(
        sa.text(
            "UPDATE audiobook SET release_notified = TRUE "
            "WHERE release_date <= CURRENT_TIMESTAMP"
        )
    )


def downgrade() -> None:
    with op.batch_alter_table("audiobook", schema=None) as batch_op:
        batch_op.drop_column("release_notified")
