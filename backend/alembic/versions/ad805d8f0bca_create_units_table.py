"""create units table

Revision ID: ad805d8f0bca
Revises: 05bd0f443177
Create Date: 2026-12-22 21:48:40.082142

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ad805d8f0bca'
down_revision: Union[str, Sequence[str], None] = '05bd0f443177'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "units",
        sa.Column("id", sa.String(length=100), nullable=False),
        sa.Column("module", sa.String(length=100), nullable=False),
        sa.Column("order_hint", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(length=50), nullable=False),
        sa.Column("target_level", sa.Integer(), nullable=False),
        sa.Column("prereq_ids", sa.JSON(), nullable=False),
        sa.Column("origin", sa.String(length=20), server_default="seed", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("target_level BETWEEN 1 AND 3", name="ck_units_target_level"),
        sa.CheckConstraint("origin IN ('seed', 'ai')", name="ck_units_origin"),
        sa.CheckConstraint("status IN ('active', 'proposed', 'rejected')", name="ck_units_status"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("units")
