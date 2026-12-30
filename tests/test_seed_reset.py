from sqlalchemy import select

from tour_aftersales_agent.models import Base, Customer
from tour_aftersales_agent.seed import reset


def read_everything(session):
    return {
        table.name: session.execute(select(table).order_by(table.c.id)).all()
        for table in Base.metadata.sorted_tables
    }


# In its own file because it would wait for the table locks held by test_seed.py.
def test_loading_twice_gives_the_same_data(session):
    reset(session)
    first = read_everything(session)
    session.add(Customer(name="Extra", email="extra@example.com"))
    session.commit()

    reset(session)

    assert read_everything(session) == first
    assert len(first["bookings"]) == 50
