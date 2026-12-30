"""Customers, bookings and passengers

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_customers"),
        sa.UniqueConstraint("email", name="uq_customers_email"),
    )
    op.create_table(
        "bookings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("reference", sa.String(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("fare", sa.String(), nullable=False),
        sa.Column("terms", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customers.id"], name="fk_bookings_customer_id"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.UniqueConstraint("reference", name="uq_bookings_reference"),
    )
    op.create_table(
        "passengers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=False),
        sa.Column("departure_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("refund_cap_percent", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "price_cents >= 0", name=op.f("ck_passengers_price_not_negative")
        ),
        sa.CheckConstraint(
            "refund_cap_percent BETWEEN 0 AND 100",
            name=op.f("ck_passengers_refund_cap_percent"),
        ),
        sa.CheckConstraint(
            "status IN ('booked', 'cancelled', 'no_show')",
            name=op.f("ck_passengers_status"),
        ),
        sa.ForeignKeyConstraint(
            ["booking_id"], ["bookings.id"], name="fk_passengers_booking_id"
        ),
        sa.ForeignKeyConstraint(
            ["departure_id"], ["departures.id"], name="fk_passengers_departure_id"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_passengers"),
    )


def downgrade() -> None:
    op.drop_table("passengers")
    op.drop_table("bookings")
    op.drop_table("customers")
