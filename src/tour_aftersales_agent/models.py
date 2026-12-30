"""Database tables."""

from dataclasses import asdict
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, ClassVar

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Dialect,
    Enum,
    ForeignKey,
    MetaData,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from tour_aftersales_agent.deadlines import to_utc
from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier


class UtcDateTime(TypeDecorator[datetime]):
    """Timezone-aware datetime, always read back in UTC.

    PostgreSQL would accept a naive datetime and assume a timezone. This rejects it.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        return None if value is None else to_utc(value)

    def process_result_value(
        self, value: datetime | None, dialect: Dialect
    ) -> datetime | None:
        return None if value is None else value.astimezone(UTC)


class BookingTermsJson(TypeDecorator[BookingTerms]):
    """Booking terms as JSON. Reading them runs the same validation as creating them."""

    # Without none_as_null, None would be stored as a JSON null and pass NOT NULL.
    impl = JSONB(none_as_null=True)
    cache_ok = True

    def process_bind_param(
        self, value: BookingTerms | None, dialect: Dialect
    ) -> dict[str, Any] | None:
        return None if value is None else asdict(value)

    def process_result_value(
        self, value: dict[str, Any] | None, dialect: Dialect
    ) -> BookingTerms | None:
        if value is None:
            return None
        date_change = value["date_change"]
        return BookingTerms(
            refund_tiers=tuple(RefundTier(**tier) for tier in value["refund_tiers"]),
            date_change=None if date_change is None else DateChangeTerms(**date_change),
            no_show_percent=value["no_show_percent"],
        )


class PassengerStatus(StrEnum):
    BOOKED = "booked"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"


class Base(DeclarativeBase):
    # Fixed names, so that migrations can refer to every constraint.
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        }
    )
    type_annotation_map: ClassVar = {
        datetime: UtcDateTime,
        BookingTerms: BookingTermsJson,
        # Text with a check constraint: easier to change than a PostgreSQL enum.
        PassengerStatus: Enum(
            PassengerStatus,
            name="status",
            native_enum=False,
            create_constraint=True,
            length=20,
            values_callable=lambda statuses: [status.value for status in statuses],
        ),
    }


class Tour(Base):
    __tablename__ = "tours"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    # IANA name, such as America/New_York. Needed to know which local day a
    # departure falls on, because departures are stored in UTC.
    timezone: Mapped[str]

    departures: Mapped[list["Departure"]] = relationship(back_populates="tour")


class Departure(Base):
    __tablename__ = "departures"
    __table_args__ = (
        UniqueConstraint("tour_id", "departs_at"),
        CheckConstraint("capacity > 0", name="capacity_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id"))
    departs_at: Mapped[datetime]
    capacity: Mapped[int]
    # Set only if the operator cancelled the departure.
    cancelled_at: Mapped[datetime | None]

    tour: Mapped[Tour] = relationship(back_populates="departures")
    passengers: Mapped[list["Passenger"]] = relationship(back_populates="departure")


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)

    bookings: Mapped[list["Booking"]] = relationship(back_populates="customer")


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    # The code the customer knows, such as BK-1042.
    reference: Mapped[str] = mapped_column(unique=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    # Only a label. The rules come from the terms.
    fare: Mapped[str]
    terms: Mapped[BookingTerms]

    customer: Mapped[Customer] = relationship(back_populates="bookings")
    passengers: Mapped[list["Passenger"]] = relationship(back_populates="booking")


class Passenger(Base):
    __tablename__ = "passengers"
    __table_args__ = (
        CheckConstraint("price_cents >= 0", name="price_not_negative"),
        CheckConstraint(
            "refund_cap_percent BETWEEN 0 AND 100", name="refund_cap_percent"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"))
    departure_id: Mapped[int] = mapped_column(ForeignKey("departures.id"))
    name: Mapped[str]
    price_cents: Mapped[int]
    status: Mapped[PassengerStatus] = mapped_column(default=PassengerStatus.BOOKED)
    # Lowered by date changes that the customer chose. 100 means no cap.
    refund_cap_percent: Mapped[int] = mapped_column(default=100)

    booking: Mapped[Booking] = relationship(back_populates="passengers")
    departure: Mapped[Departure] = relationship(back_populates="passengers")
