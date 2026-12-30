"""Random bookings that surround the designed ones, so that searches are realistic.

They use their own customers and tours, so they cannot change a designed case. For
example, a new departure of Island Sailing would give case 4 the seats it must lack.
"""

from datetime import datetime, timedelta
from itertools import product
from random import Random
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from tour_aftersales_agent.fares import flexible, non_refundable, standard
from tour_aftersales_agent.models import (
    Booking,
    Customer,
    Departure,
    Passenger,
    PassengerStatus,
    Tour,
)

SEED = 2027
BOOKINGS = 35
CUSTOMERS = 25  # Fewer than bookings, so that ten customers have two.

# Name, timezone, local hour and price in cents.
TOURS = [
    ("Lighthouse Bike Ride", "America/New_York", 9, 5_500),
    ("Forest Zipline", "America/Denver", 11, 8_900),
    ("Sunset Jazz Cruise", "America/New_York", 19, 11_000),
]
# From last week to a month ahead.
DEPARTURE_DAYS = range(-6, 31, 4)

FARES = [
    ("Flexible", flexible(50)),
    ("Flexible", flexible(100)),
    ("Standard", standard(50)),
    ("Standard", standard(100)),
    ("Non-refundable", non_refundable()),
]
FIRST_NAMES = ["Ada", "Ben", "Cleo", "Dan", "Eva", "Finn", "Gina", "Hal", "Iris", "Joe"]
LAST_NAMES = ["Abbot", "Birch", "Crane", "Drake", "Ellis", "Flint"]


def add_filler(session: Session, now: datetime) -> None:
    """Add the same bookings on every run, starting at BK-2001."""
    random = Random(SEED)

    departures = []
    prices = {}
    for name, timezone, hour, price_cents in TOURS:
        tour = Tour(name=name, timezone=timezone)
        prices[name] = price_cents
        for days in DEPARTURE_DAYS:
            day = now.date() + timedelta(days=days)
            departs_at = datetime(
                day.year, day.month, day.day, hour, tzinfo=ZoneInfo(timezone)
            )
            capacity = random.randint(4, 8)
            departures.append(
                Departure(tour=tour, departs_at=departs_at, capacity=capacity)
            )

    session.add_all(departures)

    names = [" ".join(name) for name in product(FIRST_NAMES, LAST_NAMES)]
    customers = [
        Customer(name=name, email=f"{name.lower().replace(' ', '.')}@example.com")
        for name in random.sample(names, CUSTOMERS)
    ]

    holders = customers + random.sample(customers, BOOKINGS - CUSTOMERS)

    for number, customer in enumerate(holders, start=1):
        fare, terms = random.choice(FARES)
        booking = Booking(
            reference=f"BK-{2000 + number}", customer=customer, fare=fare, terms=terms
        )
        size = random.choices([1, 2, 3, 4], weights=[4, 4, 2, 1])[0]
        # Cancelled passengers count too, which is stricter than needed.
        departure = random.choice(
            [d for d in departures if d.capacity - len(d.passengers) >= size]
        )
        companions = random.sample([n for n in names if n != customer.name], size - 1)
        for name in (customer.name, *companions):
            passenger = Passenger(
                booking=booking,
                departure=departure,
                name=name,
                price_cents=prices[departure.tour.name],
                status=_random_status(random, departed=departure.departs_at < now),
            )
            session.add(passenger)


def _random_status(random: Random, *, departed: bool) -> PassengerStatus:
    """About one in five passengers cancelled, or did not show up if it departed."""
    if random.random() >= 0.2:
        return PassengerStatus.BOOKED
    return PassengerStatus.NO_SHOW if departed else PassengerStatus.CANCELLED
