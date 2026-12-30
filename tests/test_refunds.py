from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from tour_aftersales_agent.fares import flexible, non_refundable, standard
from tour_aftersales_agent.policies import load_policies
from tour_aftersales_agent.refunds import refund_customer_cancellation
from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier

DEPARTURE = datetime(2027, 3, 18, 12, 0, tzinfo=UTC)
PRICE = 10_000
SECOND = timedelta(seconds=1)

# Same shape as no template: three tiers and unusual percentages.
CUSTOM = BookingTerms(
    refund_tiers=(RefundTier(90, 240), RefundTier(70, 100), RefundTier(55, 12)),
    date_change=DateChangeTerms(fee_percent=5, hours_before=36),
    no_show_percent=50,
)


def refund_at(terms, now, price=PRICE):
    return refund_customer_cancellation(price, terms, DEPARTURE, now)


@pytest.mark.parametrize(
    ("terms", "deadline_hours", "until_deadline", "after_deadline"),
    [
        pytest.param(flexible(50), 24, 100, 50, id="flexible, charge 50"),
        pytest.param(flexible(100), 24, 100, 0, id="flexible, charge 100"),
        pytest.param(standard(50), 168, 100, 50, id="standard first, charge 50"),
        pytest.param(standard(50), 48, 50, 50, id="standard last, charge 50"),
        pytest.param(standard(100), 168, 100, 50, id="standard first, charge 100"),
        pytest.param(standard(100), 48, 50, 0, id="standard last, charge 100"),
        pytest.param(CUSTOM, 240, 90, 70, id="custom first"),
        pytest.param(CUSTOM, 100, 70, 55, id="custom second"),
        pytest.param(CUSTOM, 12, 55, 50, id="custom last"),
    ],
)
def test_refund_around_each_deadline(
    terms, deadline_hours, until_deadline, after_deadline
):
    deadline = DEPARTURE - timedelta(hours=deadline_hours)

    assert refund_at(terms, deadline - SECOND).percent == until_deadline
    assert refund_at(terms, deadline).percent == until_deadline
    assert refund_at(terms, deadline + SECOND).percent == after_deadline


@pytest.mark.parametrize("hours", [1000, 72, 1, 0])
def test_non_refundable_never_refunds(hours):
    refund = refund_at(non_refundable(), DEPARTURE - timedelta(hours=hours))

    assert refund.amount_cents == 0
    assert refund.policy_ids == ("LATE-REFUND",)


def test_reports_the_tier_applied():
    refund = refund_at(standard(100), DEPARTURE - timedelta(hours=72))

    assert refund.amount_cents == 5_000
    assert refund.tier == RefundTier(percent=50, hours_before=48)
    assert refund.policy_ids == ("DEADLINES",)


def test_reports_the_late_refund():
    refund = refund_at(standard(50), DEPARTURE - timedelta(hours=1))

    assert refund.amount_cents == 5_000
    assert refund.tier is None
    assert refund.policy_ids == ("DEADLINES", "LATE-REFUND")


@pytest.mark.parametrize(
    ("price", "percent", "expected"),
    [
        pytest.param(9_999, 50, 5_000, id="half a cent goes up"),
        pytest.param(101, 70, 71, id="0.70 goes up"),
        pytest.param(101, 90, 91, id="0.90 goes up"),
        pytest.param(103, 70, 72, id="0.10 goes down"),
    ],
)
def test_rounds_to_the_nearest_cent(price, percent, expected):
    terms = BookingTerms(
        refund_tiers=(RefundTier(percent, 24),),
        date_change=DateChangeTerms(fee_percent=0, hours_before=24),
        no_show_percent=100,
    )
    refund = refund_at(terms, DEPARTURE - timedelta(hours=24), price=price)

    assert refund.amount_cents == expected
    assert refund.policy_ids == ("DEADLINES", "ROUNDING")


def test_every_returned_policy_id_exists():
    refund = refund_at(flexible(50), DEPARTURE, price=9_999)

    assert refund.policy_ids == ("DEADLINES", "LATE-REFUND", "ROUNDING")
    assert set(refund.policy_ids) <= set(load_policies())


def test_deadline_counts_real_hours_across_a_clock_change():
    # New York moves its clocks forward on 2027-03-14, so 24 real hours before
    # 10:00 that day is 09:00 the day before, not 10:00.
    new_york = ZoneInfo("America/New_York")
    departure = datetime(2027, 3, 14, 10, 0, tzinfo=new_york)
    deadline = datetime(2027, 3, 13, 9, 0, tzinfo=new_york)

    def percent_at(now):
        return refund_customer_cancellation(
            PRICE, flexible(100), departure, now
        ).percent

    assert percent_at(deadline) == 100
    assert percent_at(deadline + SECOND) == 0


def test_rejects_cancellation_after_departure():
    with pytest.raises(ValueError, match="already passed"):
        refund_at(flexible(50), DEPARTURE + SECOND)


def test_rejects_negative_price():
    with pytest.raises(ValueError, match="negative"):
        refund_at(flexible(50), DEPARTURE, price=-1)


def test_rejects_naive_datetimes():
    naive = DEPARTURE.replace(tzinfo=None)

    with pytest.raises(ValueError, match="timezone-aware"):
        refund_customer_cancellation(PRICE, flexible(50), naive, DEPARTURE)
    with pytest.raises(ValueError, match="timezone-aware"):
        refund_customer_cancellation(PRICE, flexible(50), DEPARTURE, naive)
