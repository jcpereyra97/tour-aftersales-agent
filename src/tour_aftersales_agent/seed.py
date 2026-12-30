"""Example data. All of it is invented.

Run `python -m tour_aftersales_agent.seed` to replace everything in the database.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from tour_aftersales_agent.database import make_engine
from tour_aftersales_agent.fares import flexible, non_refundable, standard
from tour_aftersales_agent.filler import add_filler
from tour_aftersales_agent.models import (
    Base,
    Booking,
    Customer,
    Departure,
    Passenger,
    PassengerStatus,
    Tour,
)
from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier

NEW_YORK = ZoneInfo("America/New_York")
DENVER = ZoneInfo("America/Denver")

# "Now" for the example data: a Monday at noon. Fixed, so that every case always
# gives the same result. Hours before departure below are counted from here.
REFERENCE_NOW = datetime(2027, 3, 15, 12, 0, tzinfo=NEW_YORK)

KAYAK_PRICE = 7_995  # Odd on purpose: half of it is not a whole cent.
FOOD_PRICE = 6_500
CANYON_PRICE = 15_000
SAILING_PRICE = 12_000


def reset(session: Session) -> None:
    """Delete everything and load the example data."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    session.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    add_scenarios(session)
    # Scenarios first, so that their IDs do not depend on the filler.
    session.flush()
    add_filler(session, REFERENCE_NOW)
    session.flush()


def add_scenarios(session: Session) -> None:
    """Add 15 bookings, each designed for one case. BK-1001 is case 1, and so on."""
    kayak = Tour(name="Harbor Kayak", timezone="America/New_York")
    food = Tour(name="Old Town Food Walk", timezone="America/New_York")
    canyon = Tour(name="Red Canyon Day Trip", timezone="America/Denver")
    sailing = Tour(name="Island Sailing", timezone="America/New_York")

    def departure(tour: Tour, *when: int, tz=NEW_YORK, capacity=12) -> Departure:
        """`when` is month, day, hour, in local time."""
        departs_at = datetime(2027, *when, tzinfo=tz)
        return Departure(tour=tour, departs_at=departs_at, capacity=capacity)

    kayak_thu_18 = departure(kayak, 3, 18, 12)  # 72 h
    kayak_sat_20 = departure(kayak, 3, 20, 10)
    kayak_thu_25 = departure(kayak, 3, 25, 12)
    kayak_apr_15 = departure(kayak, 4, 15, 12)
    food_sun_14 = departure(food, 3, 14, 10)  # Yesterday
    food_mon_15 = departure(food, 3, 15, 17)  # 5 h
    food_wed_17 = departure(food, 3, 17, 12)  # 48 h
    food_thu_18 = departure(food, 3, 18, 18)
    canyon_wed_17 = departure(canyon, 3, 17, 8, tz=DENVER)
    canyon_wed_17.cancelled_at = REFERENCE_NOW - timedelta(hours=3)  # Bad weather
    canyon_wed_24 = departure(canyon, 3, 24, 8, tz=DENVER)
    canyon_wed_31 = departure(canyon, 3, 31, 8, tz=DENVER)
    sailing_sat_20 = departure(sailing, 3, 20, 10)
    # Case 15 takes three of these four seats.
    sailing_sat_27 = departure(sailing, 3, 27, 10, capacity=4)
    session.add_all([kayak, food, canyon, sailing])

    def customer(name: str) -> Customer:
        email = f"{name.lower().replace(' ', '.')}@example.com"
        return Customer(name=name, email=email)

    def book(
        case: int,
        customer: Customer,
        fare: str,
        terms: BookingTerms,
        departure: Departure,
        price_cents: int,
        *companions: str,
    ) -> list[Passenger]:
        booking = Booking(
            reference=f"BK-{1000 + case}", customer=customer, fare=fare, terms=terms
        )
        passengers = [
            Passenger(
                booking=booking, departure=departure, name=name, price_cents=price_cents
            )
            for name in (customer.name, *companions)
        ]
        session.add_all(passengers)
        return passengers

    # 1 and 2. Ambiguous: "cancel my Thursday tour" matches both bookings.
    alice = customer("Alice Morgan")
    book(1, alice, "Standard", standard(100), kayak_thu_18, KAYAK_PRICE)
    book(2, alice, "Flexible", flexible(50), food_thu_18, FOOD_PRICE)

    # 3. Combined request: cancel two passengers and move the other two.
    book(
        3,
        customer("Brian Castle"),
        "Standard",
        standard(100),
        kayak_sat_20,
        KAYAK_PRICE,
        "Dana Castle",
        "Eli Castle",
        "Fay Castle",
    )

    # 4. The same request, but the only other departure has one seat left.
    book(
        4,
        customer("Carla Stone"),
        "Standard",
        standard(100),
        sailing_sat_20,
        SAILING_PRICE,
        "Hugo Stone",
        "Ivy Stone",
        "Jack Stone",
    )

    # 5. The operator cancelled a non-refundable booking because of the weather.
    book(
        5,
        customer("Derek Hill"),
        "Non-refundable",
        non_refundable(),
        canyon_wed_17,
        CANYON_PRICE,
    )

    # 6. No refund applies, but a date change does.
    book(
        6,
        customer("Elena Frost"),
        "Non-refundable",
        non_refundable(),
        canyon_wed_24,
        CANYON_PRICE,
    )

    # 7. Full refund, well before the deadline.
    book(
        7,
        customer("Felix Ward"),
        "Flexible",
        flexible(100),
        canyon_wed_31,
        CANYON_PRICE,
    )

    # 8. Partial refund, 72 h before. Half of the price is rounded up.
    book(
        8,
        customer("Grace Nolan"),
        "Standard",
        standard(100),
        kayak_thu_18,
        KAYAK_PRICE,
    )

    # 9. Late refund: 5 h before, with a 50% no-show charge.
    book(
        9,
        customer("Henry Vale"),
        "Flexible",
        flexible(50),
        food_mon_15,
        FOOD_PRICE,
    )

    # 10. Exactly at the 48 h deadline, which still counts.
    book(
        10,
        customer("Irene Cole"),
        "Standard",
        standard(100),
        food_wed_17,
        FOOD_PRICE,
    )

    # 11. No-show with a 50% charge.
    [no_show] = book(
        11,
        customer("Jonas Reed"),
        "Standard",
        standard(50),
        food_sun_14,
        FOOD_PRICE,
    )
    no_show.status = PassengerStatus.NO_SHOW

    # 12. The booking does not allow date changes.
    no_changes = BookingTerms(
        refund_tiers=(RefundTier(100, 72),), date_change=None, no_show_percent=100
    )
    book(
        12,
        customer("Karen Lowe"),
        "Flexible",
        no_changes,
        kayak_thu_25,
        KAYAK_PRICE,
    )

    # 13. An earlier date change left a 50% cap on a refund that would be 100%.
    [moved] = book(
        13,
        customer("Liam Porter"),
        "Standard",
        standard(100),
        kayak_apr_15,
        KAYAK_PRICE,
    )
    moved.refund_cap_percent = 50

    # 14. One passenger had already cancelled when the operator cancelled.
    _, already_cancelled = book(
        14,
        customer("Mia Dalton"),
        "Standard",
        standard(100),
        canyon_wed_17,
        CANYON_PRICE,
        "Noah Dalton",
    )
    already_cancelled.status = PassengerStatus.CANCELLED

    # 15. The fare says Standard, but the terms are its own: 60% now, not 100%.
    own_terms = BookingTerms(
        refund_tiers=(RefundTier(90, 14 * 24), RefundTier(60, 5 * 24)),
        date_change=DateChangeTerms(fee_percent=15, hours_before=96),
        no_show_percent=100,
    )
    book(
        15,
        customer("Oscar Finch"),
        "Standard",
        own_terms,
        sailing_sat_27,
        SAILING_PRICE,
        "Paula Finch",
        "Quinn Finch",
    )


def main() -> None:
    engine = make_engine()
    with Session(engine) as session, session.begin():
        reset(session)
        count = session.query(Booking).count()
    engine.dispose()
    print(f"Loaded {count} bookings")


if __name__ == "__main__":
    main()
