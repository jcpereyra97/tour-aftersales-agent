"""Tours and departures

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tours",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("timezone", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tours"),
        sa.UniqueConstraint("name", name="uq_tours_name"),
    )
    op.create_table(
        "departures",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tour_id", sa.Integer(), nullable=False),
        sa.Column("departs_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "capacity > 0", name=op.f("ck_departures_capacity_positive")
        ),
        sa.ForeignKeyConstraint(
            ["tour_id"], ["tours.id"], name="fk_departures_tour_id"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_departures"),
        sa.UniqueConstraint(
            "tour_id", "departs_at", name="uq_departures_tour_id_departs_at"
        ),
    )


def downgrade() -> None:
    op.drop_table("departures")
    op.drop_table("tours")
