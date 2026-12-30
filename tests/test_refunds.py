from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from tour_aftersales_agent.fares import flexible, non_refundable, standard
from tour_aftersales_agent.policies import load_policies
from tour_aftersales_agent.refunds import Cause, calculate_refund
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


def refund_at(
    terms,
    now,
    *,
    price=PRICE,
    departure=DEPARTURE,
    operator_cancelled=False,
    no_show=False,
    cap=100,
):
    return calculate_refund(
        price,
        terms,
        departure,
        now,
        operator_cancelled=operator_cancelled,
        no_show=no_show,
        refund_cap_percent=cap,
    )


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
    assert refund.cause == Cause.CUSTOMER_CANCELLATION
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


@pytest.mark.parametrize("hours", [240, 1, -1])
def test_operator_cancellation_refunds_a_non_refundable_fare(hours):
    # For example, the operator cancels because of the weather.
    refund = refund_at(
        non_refundable(), DEPARTURE - timedelta(hours=hours), operator_cancelled=True
    )

    assert refund.amount_cents == PRICE
    assert refund.cause == Cause.OPERATOR_CANCELLATION
    assert refund.tier is None
    assert refund.policy_ids == ("OPERATOR-CANCELLATION",)


def test_operator_cancellation_overrides_a_no_show():
    refund = refund_at(
        standard(100), DEPARTURE + SECOND, operator_cancelled=True, no_show=True
    )

    assert refund.amount_cents == PRICE
    assert refund.cause == Cause.OPERATOR_CANCELLATION


@pytest.mark.parametrize(
    ("terms", "expected"),
    [
        pytest.param(flexible(50), 5_000, id="flexible, charge 50"),
        pytest.param(flexible(100), 0, id="flexible, charge 100"),
        pytest.param(standard(50), 5_000, id="standard, charge 50"),
        pytest.param(standard(100), 0, id="standard, charge 100"),
        pytest.param(non_refundable(), 0, id="non-refundable"),
    ],
)
def test_no_show_pays_the_charge(terms, expected):
    refund = refund_at(terms, DEPARTURE + timedelta(days=1), no_show=True)

    assert refund.amount_cents == expected
    assert refund.cause == Cause.NO_SHOW
    assert refund.tier is None
    assert refund.policy_ids == ("NO-SHOW",)


def test_rejects_no_show_before_departure():
    with pytest.raises(ValueError, match="before departure"):
        refund_at(flexible(50), DEPARTURE - SECOND, no_show=True)

    assert refund_at(flexible(50), DEPARTURE, no_show=True).cause == Cause.NO_SHOW


@pytest.mark.parametrize(
    ("cap", "percent", "policy_ids"),
    [
        pytest.param(100, 100, ("DEADLINES",), id="no cap"),
        pytest.param(50, 50, ("DEADLINES", "REFUND-CAP"), id="cap below the tier"),
    ],
)
def test_cap_limits_the_refund_tier(cap, percent, policy_ids):
    refund = refund_at(standard(100), DEPARTURE - timedelta(days=30), cap=cap)

    assert refund.percent == percent
    assert refund.tier == RefundTier(percent=100, hours_before=168)
    assert refund.policy_ids == policy_ids


def test_cap_equal_to_the_tier_is_not_cited():
    refund = refund_at(standard(100), DEPARTURE - timedelta(hours=72), cap=50)

    assert refund.percent == 50
    assert refund.policy_ids == ("DEADLINES",)


def test_operator_cancellation_ignores_the_cap():
    refund = refund_at(standard(100), DEPARTURE, cap=0, operator_cancelled=True)

    assert refund.percent == 100
    assert refund.policy_ids == ("OPERATOR-CANCELLATION",)


@pytest.mark.parametrize(("terms", "cap"), [(standard(50), 49), (standard(100), 101)])
def test_rejects_impossible_cap(terms, cap):
    with pytest.raises(ValueError, match="Refund cap"):
        refund_at(terms, DEPARTURE, cap=cap)


def test_every_returned_policy_id_exists():
    # An odd price, so that every 50% refund is also rounded.
    refunds = [
        refund_at(flexible(50), DEPARTURE, price=9_999),
        refund_at(flexible(50), DEPARTURE, price=9_999, no_show=True),
        refund_at(flexible(50), DEPARTURE, price=9_999, operator_cancelled=True),
        refund_at(flexible(50), DEPARTURE - timedelta(days=30), cap=50),
    ]
    returned = {policy_id for refund in refunds for policy_id in refund.policy_ids}

    assert returned == {
        "DEADLINES",
        "LATE-REFUND",
        "NO-SHOW",
        "OPERATOR-CANCELLATION",
        "REFUND-CAP",
        "ROUNDING",
    }
    assert returned <= set(load_policies())


def test_deadline_counts_real_hours_across_a_clock_change():
    # New York moves its clocks forward on 2027-03-14, so 24 real hours before
    # 10:00 that day is 09:00 the day before, not 10:00.
    new_york = ZoneInfo("America/New_York")
    departure = datetime(2027, 3, 14, 10, 0, tzinfo=new_york)
    deadline = datetime(2027, 3, 13, 9, 0, tzinfo=new_york)

    def percent_at(now):
        return refund_at(flexible(100), now, departure=departure).percent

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
        refund_at(flexible(50), DEPARTURE, departure=naive)
    with pytest.raises(ValueError, match="timezone-aware"):
        refund_at(flexible(50), naive)
