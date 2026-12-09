"""add_teacher_subject_ids

Revision ID: daec192de0e2
Revises: f8b6e614d230
Create Date: 2026-12-07 18:24:29.072634

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'daec192de0e2'
down_revision: Union[str, Sequence[str], None] = 'f8b6e614d230'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "teachers",
        sa.Column(
            "subject_ids",
            sa.JSON(),
            server_default=sa.text("'[]'::json"),
            nullable=False
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("teachers", "subject_ids")
