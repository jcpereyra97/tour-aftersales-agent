from tour_aftersales_agent.models import Booking, Customer
from tour_aftersales_agent.seed import reset


# In its own file because it would wait for the table locks held by test_seed.py.
def test_loading_twice_replaces_the_data(session):
    reset(session)
    session.add(Customer(name="Extra", email="extra@example.com"))
    session.commit()

    reset(session)
    session.expunge_all()

    bookings = session.query(Booking).order_by(Booking.id).all()
    assert [(booking.id, booking.reference) for booking in bookings] == [
        (case, f"BK-{1000 + case}") for case in range(1, 16)
    ]
    assert session.query(Customer).filter_by(name="Extra").count() == 0
