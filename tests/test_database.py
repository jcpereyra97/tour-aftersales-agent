from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError, StatementError

from tour_aftersales_agent.models import Departure, Tour

DEPARTS_AT = datetime(2027, 3, 18, 12, 0, tzinfo=UTC)


@pytest.fixture
def tour(session):
    tour = Tour(name="Harbor Kayak", timezone="America/New_York")
    session.add(tour)
    session.flush()
    return tour


def test_migrations_match_the_models(alembic_config, engine):
    command.check(alembic_config)


def test_migrations_can_be_undone(alembic_config, engine):
    command.downgrade(alembic_config, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]

    command.upgrade(alembic_config, "head")
    assert {"tours", "departures"} <= set(inspect(engine).get_table_names())


def test_stores_a_departure_and_reads_it_in_utc(session, tour):
    local = DEPARTS_AT.astimezone(ZoneInfo(tour.timezone))
    departure = Departure(tour=tour, departs_at=local, capacity=8)
    session.add(departure)
    session.commit()

    assert departure.departs_at == DEPARTS_AT
    assert departure.departs_at.tzinfo is UTC
    assert departure.cancelled_at is None
    assert tour.departures == [departure]


def test_rejects_naive_datetimes(session, tour):
    naive = DEPARTS_AT.replace(tzinfo=None)
    session.add(Departure(tour=tour, departs_at=naive, capacity=8))

    with pytest.raises(StatementError, match="timezone-aware"):
        session.flush()


@pytest.mark.parametrize("capacity", [0, -1])
def test_rejects_departure_without_seats(session, tour, capacity):
    session.add(Departure(tour=tour, departs_at=DEPARTS_AT, capacity=capacity))

    with pytest.raises(IntegrityError, match="ck_departures_capacity_positive"):
        session.flush()


def test_rejects_two_departures_of_a_tour_at_the_same_time(session, tour):
    session.add(Departure(tour=tour, departs_at=DEPARTS_AT, capacity=8))
    session.add(
        Departure(tour=tour, departs_at=DEPARTS_AT + timedelta(days=1), capacity=8)
    )
    session.flush()

    session.add(Departure(tour=tour, departs_at=DEPARTS_AT, capacity=4))
    with pytest.raises(IntegrityError, match="uq_departures_tour_id_departs_at"):
        session.flush()


def test_rejects_departure_of_unknown_tour(session):
    session.add(Departure(tour_id=0, departs_at=DEPARTS_AT, capacity=8))

    with pytest.raises(IntegrityError, match="fk_departures_tour_id"):
        session.flush()
