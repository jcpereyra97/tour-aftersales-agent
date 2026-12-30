"""Database tables."""

from datetime import UTC, datetime
from typing import ClassVar

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Dialect,
    ForeignKey,
    MetaData,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from tour_aftersales_agent.deadlines import to_utc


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
    type_annotation_map: ClassVar = {datetime: UtcDateTime}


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
