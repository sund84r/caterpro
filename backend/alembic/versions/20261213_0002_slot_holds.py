"""Per-date meal slot holds for atomic capacity.

Revision ID: 20261213_0002
Revises: 20261213_0001
Create Date: 2026-12-13
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20261213_0002"
down_revision: Union[str, None] = "20261213_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "slot_holds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("meal_slot_id", sa.Integer(), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("booked_count", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["meal_slot_id"], ["meal_slots.id"]),
        sa.UniqueConstraint("meal_slot_id", "event_date", name="uq_slot_hold_day"),
    )


def downgrade() -> None:
    op.drop_table("slot_holds")
