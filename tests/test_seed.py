from collections import Counter
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.orm import Session

from tour_aftersales_agent.date_changes import Denial, calculate_date_change
from tour_aftersales_agent.filler import DEPARTURE_DAYS, TOURS
from tour_aftersales_agent.models import Booking, Departure, PassengerStatus, Tour
from tour_aftersales_agent.refunds import calculate_refund
from tour_aftersales_agent.seed import REFERENCE_NOW, reset

BOOKED = PassengerStatus.BOOKED
FILLER_TOURS = [name for name, *_ in TOURS]


@pytest.fixture(scope="module")
def seeded(engine):
    """Loaded once for this file, because it is slow. Tests must not change it."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            reset(session)
            session.commit()
            session.expunge_all()
            yield session
        transaction.rollback()


def get_booking(session, case):
    return session.query(Booking).filter_by(reference=f"BK-{1000 + case}").one()


def calculate(function, passenger):
    return function(
        passenger.price_cents,
        passenger.booking.terms,
        passenger.departure.departs_at,
        REFERENCE_NOW,
        operator_cancelled=passenger.departure.cancelled_at is not None,
        no_show=passenger.status == PassengerStatus.NO_SHOW,
        refund_cap_percent=passenger.refund_cap_percent,
    )


def seats_left(departure):
    taken = [p for p in departure.passengers if p.status != PassengerStatus.CANCELLED]
    return departure.capacity - len(taken)


# One row per case: refund and date change fee for each passenger, in cents.
# A denied date change shows its reason instead of a fee.
@pytest.mark.parametrize(
    ("case", "refund", "date_change"),
    [
        pytest.param(1, 3_998, 799, id="1 ambiguous, kayak"),
        pytest.param(2, 6_500, 0, id="2 ambiguous, food walk"),
        pytest.param(3, 3_998, 799, id="3 combined request"),
        pytest.param(4, 6_000, 1_200, id="4 combined request, no seats"),
        pytest.param(5, 15_000, 0, id="5 operator cancelled"),
        pytest.param(6, 0, 3_000, id="6 only a date change"),
        pytest.param(7, 15_000, 0, id="7 full refund"),
        pytest.param(8, 3_998, 799, id="8 partial refund"),
        pytest.param(9, 3_250, Denial.DEADLINE_PASSED, id="9 late refund"),
        pytest.param(10, 3_250, 650, id="10 exactly at the deadline"),
        pytest.param(11, 3_250, Denial.NO_SHOW, id="11 no-show"),
        pytest.param(12, 7_995, Denial.NOT_IN_TERMS, id="12 no date changes"),
        pytest.param(13, 3_998, 799, id="13 refund cap"),
        pytest.param(14, 15_000, 0, id="14 operator, one already cancelled"),
        pytest.param(15, 7_200, 1_800, id="15 own terms"),
    ],
)
def test_outcome_of_each_case(seeded, case, refund, date_change):
    passengers = get_booking(seeded, case).passengers
    active = [p for p in passengers if p.status != PassengerStatus.CANCELLED]
    assert active

    for passenger in active:
        change = calculate(calculate_date_change, passenger)
        assert calculate(calculate_refund, passenger).amount_cents == refund
        assert (change.denial or change.fee_cents) == date_change


def test_one_customer_has_two_bookings_on_the_same_thursday(seeded):
    bookings = [get_booking(seeded, case) for case in (1, 2)]
    days = set()
    for booking in bookings:
        departure = booking.passengers[0].departure
        local = departure.departs_at.astimezone(ZoneInfo(departure.tour.timezone))
        days.add(local.date())

    assert bookings[0].customer == bookings[1].customer
    assert [day.strftime("%A") for day in days] == ["Thursday"]


@pytest.mark.parametrize(
    ("case", "enough"), [pytest.param(3, True), pytest.param(4, False)]
)
def test_seats_for_moving_two_passengers(seeded, case, enough):
    passengers = get_booking(seeded, case).passengers
    current = passengers[0].departure
    seats = [
        seats_left(departure)
        for departure in current.tour.departures
        if departure is not current and departure.departs_at > REFERENCE_NOW
    ]

    assert len(passengers) == 4
    assert (max(seats) >= 2) == enough
    if not enough:
        assert seats == [1]


def test_already_cancelled_passenger(seeded):
    booking = get_booking(seeded, 14)

    assert Counter(p.status for p in booking.passengers) == {
        BOOKED: 1,
        PassengerStatus.CANCELLED: 1,
    }
    assert booking.passengers[0].departure.cancelled_at is not None


def test_no_departure_exceeds_its_capacity(seeded):
    assert all(seats_left(departure) >= 0 for departure in seeded.query(Departure))


def test_filler_does_not_touch_the_designed_cases(seeded):
    def used_by(prefix):
        bookings = seeded.query(Booking).filter(Booking.reference.startswith(prefix))
        customers, tours = set(), set()
        for booking in bookings:
            customers.add(booking.customer.name)
            tours |= {p.departure.tour.name for p in booking.passengers}
        return bookings.count(), customers, tours

    designed_count, designed_customers, designed_tours = used_by("BK-1")
    filler_count, filler_customers, filler_tours = used_by("BK-2")

    assert (designed_count, filler_count) == (15, 35)
    assert not designed_customers & filler_customers
    assert not designed_tours & filler_tours


def test_filler_keeps_departures_without_passengers(seeded):
    departures = seeded.query(Departure).join(Tour).filter(Tour.name.in_(FILLER_TOURS))

    assert departures.count() == len(FILLER_TOURS) * len(DEPARTURE_DAYS)
    assert any(not departure.passengers for departure in departures)


def test_filler_statuses_fit_the_departure_time(seeded):
    departed = Counter()
    upcoming = Counter()
    for booking in seeded.query(Booking).filter(Booking.reference.startswith("BK-2")):
        for p in booking.passengers:
            counter = departed if p.departure.departs_at < REFERENCE_NOW else upcoming
            counter[p.status] += 1

    assert set(departed) == {BOOKED, PassengerStatus.NO_SHOW}
    assert set(upcoming) == {BOOKED, PassengerStatus.CANCELLED}
