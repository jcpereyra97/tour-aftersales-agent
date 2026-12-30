from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tour_aftersales_agent.fares import non_refundable, standard
from tour_aftersales_agent.models import (
    Booking,
    Customer,
    Departure,
    Passenger,
    PassengerStatus,
    Tour,
)
from tour_aftersales_agent.terms import BookingTerms, RefundTier

DEPARTS_AT = datetime(2027, 3, 18, 12, 0, tzinfo=UTC)


@pytest.fixture
def departures(session):
    tour = Tour(name="Harbor Kayak", timezone="America/New_York")
    departures = [
        Departure(tour=tour, departs_at=DEPARTS_AT + timedelta(days=days), capacity=8)
        for days in (0, 7)
    ]
    session.add_all(departures)
    session.flush()
    return departures


@pytest.fixture
def customer(session):
    customer = Customer(name="Ana Example", email="ana@example.com")
    session.add(customer)
    session.flush()
    return customer


def make_booking(customer, reference="BK-1", terms=None):
    return Booking(
        reference=reference,
        customer=customer,
        fare="Standard",
        terms=terms or standard(100),
    )


def make_passenger(booking, departure, **changes):
    values = {"name": "Ana Example", "price_cents": 10_000} | changes
    return Passenger(booking=booking, departure=departure, **values)


def test_passengers_have_their_own_status_and_departure(session, customer, departures):
    booking = make_booking(customer)
    first, second = departures
    session.add_all(
        [
            make_passenger(booking, first, name="Stays"),
            make_passenger(
                booking, first, name="Cancelled", status=PassengerStatus.CANCELLED
            ),
            make_passenger(booking, second, name="Moved", refund_cap_percent=50),
        ]
    )
    session.commit()
    # Drop what is in memory, so that everything is read from the database.
    session.expunge_all()

    stored = session.query(Booking).filter_by(reference="BK-1").one()
    assert {
        (p.name, p.status, p.departure.departs_at, p.refund_cap_percent)
        for p in stored.passengers
    } == {
        ("Stays", PassengerStatus.BOOKED, DEPARTS_AT, 100),
        ("Cancelled", PassengerStatus.CANCELLED, DEPARTS_AT, 100),
        ("Moved", PassengerStatus.BOOKED, DEPARTS_AT + timedelta(days=7), 50),
    }


def test_same_fare_can_have_different_terms(session, customer):
    custom = BookingTerms(
        refund_tiers=(RefundTier(80, 72),), date_change=None, no_show_percent=100
    )
    session.add(make_booking(customer, "BK-1", standard(50)))
    session.add(make_booking(customer, "BK-2", custom))
    session.add(make_booking(customer, "BK-3", non_refundable()))
    session.commit()
    session.expunge_all()

    stored = session.query(Booking).order_by(Booking.reference).all()
    assert [booking.terms for booking in stored] == [
        standard(50),
        custom,
        non_refundable(),
    ]
    assert {booking.fare for booking in stored} == {"Standard"}


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        pytest.param("{no_show_percent}", "75", "No-show charge", id="charge"),
        pytest.param("{refund_tiers,0,percent}", "99.5", "whole numbers", id="decimal"),
    ],
)
def test_corrupt_terms_are_rejected_when_read(session, customer, path, value, message):
    session.add(make_booking(customer))
    session.commit()
    session.expunge_all()
    session.execute(
        text("UPDATE bookings SET terms = jsonb_set(terms, :path, :value)"),
        {"path": path, "value": value},
    )

    with pytest.raises(ValueError, match=message):
        session.query(Booking).one()


def test_rejects_booking_without_terms(session, customer):
    session.add(Booking(reference="BK-1", customer=customer, fare="X", terms=None))

    with pytest.raises(IntegrityError, match='null value in column "terms"'):
        session.flush()


@pytest.mark.parametrize(
    ("changes", "constraint"),
    [
        ({"price_cents": -1}, "ck_passengers_price_not_negative"),
        ({"refund_cap_percent": 101}, "ck_passengers_refund_cap_percent"),
        ({"refund_cap_percent": -1}, "ck_passengers_refund_cap_percent"),
    ],
)
def test_rejects_invalid_passenger(session, customer, departures, changes, constraint):
    session.add(make_passenger(make_booking(customer), departures[0], **changes))

    with pytest.raises(IntegrityError, match=constraint):
        session.flush()


def test_rejects_unknown_status(session, customer, departures):
    session.add(make_passenger(make_booking(customer), departures[0]))
    session.flush()

    with pytest.raises(IntegrityError, match="ck_passengers_status"):
        session.execute(text("UPDATE passengers SET status = 'lost'"))


def test_rejects_duplicate_reference(session, customer):
    session.add_all([make_booking(customer), make_booking(customer)])

    with pytest.raises(IntegrityError, match="uq_bookings_reference"):
        session.flush()


def test_rejects_duplicate_email(session, customer):
    session.add(Customer(name="Other", email=customer.email))

    with pytest.raises(IntegrityError, match="uq_customers_email"):
        session.flush()
