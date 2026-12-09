"""add_institute_group_and_lesson_fields

Revision ID: 05cee64fb917
Revises: daec192de0e2
Create Date: 2026-12-07 18:37:14.698212

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '05cee64fb917'
down_revision: Union[str, Sequence[str], None] = 'daec192de0e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "groups",
        sa.Column(
            "program",
            sa.String(length=150),
            server_default="",
            nullable=False
        )
    )
    op.add_column(
        "groups",
        sa.Column(
            "course",
            sa.Integer(),
            server_default="1",
            nullable=False
        )
    )
    op.add_column(
        "lessons",
        sa.Column(
            "lesson_type",
            sa.String(length=20),
            server_default="practice",
            nullable=False
        )
    )
    op.add_column(
        "lessons",
        sa.Column(
            "required_equipment",
            sa.JSON(),
            nullable=True
        )
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("lessons", "required_equipment")
    op.drop_column("lessons", "lesson_type")
    op.drop_column("groups", "course")
    op.drop_column("groups", "program")
