from datetime import UTC, datetime, timedelta

import pytest

from tour_aftersales_agent.date_changes import Denial, calculate_date_change
from tour_aftersales_agent.fares import flexible, non_refundable, standard
from tour_aftersales_agent.policies import load_policies
from tour_aftersales_agent.refunds import calculate_refund
from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier

DEPARTURE = datetime(2027, 3, 18, 12, 0, tzinfo=UTC)
PRICE = 10_000
SECOND = timedelta(seconds=1)

NO_CHANGES = BookingTerms(
    refund_tiers=(RefundTier(100, 24),), date_change=None, no_show_percent=100
)


def change_at(
    terms, now, *, price=PRICE, operator_cancelled=False, no_show=False, cap=100
):
    return calculate_date_change(
        price,
        terms,
        DEPARTURE,
        now,
        operator_cancelled=operator_cancelled,
        no_show=no_show,
        refund_cap_percent=cap,
    )


@pytest.mark.parametrize(
    ("terms", "deadline_hours", "fee"),
    [
        pytest.param(flexible(100), 24, 0, id="flexible"),
        pytest.param(standard(100), 48, 1_000, id="standard"),
        pytest.param(non_refundable(), 72, 2_000, id="non-refundable"),
    ],
)
def test_change_around_the_deadline(terms, deadline_hours, fee):
    deadline = DEPARTURE - timedelta(hours=deadline_hours)

    for now in (deadline - SECOND, deadline):
        change = change_at(terms, now)
        assert change.allowed
        assert change.fee_cents == fee
        assert change.term == terms.date_change
        assert change.policy_ids[:2] == ("DATE-CHANGE", "DEADLINES")

    late = change_at(terms, deadline + SECOND)
    assert late.denial == Denial.DEADLINE_PASSED
    assert late.fee_cents is None
    assert late.refund_cap_percent is None
    assert late.policy_ids == ("DATE-CHANGE", "DEADLINES")


def test_changing_the_date_does_not_reopen_the_refund():
    # The example in D18: Standard, USD 100, 72 h before departure.
    terms = standard(100)
    now = DEPARTURE - timedelta(hours=72)

    def cancel(departure, cap):
        return calculate_refund(
            PRICE,
            terms,
            departure,
            now,
            operator_cancelled=False,
            no_show=False,
            refund_cap_percent=cap,
        )

    before = cancel(DEPARTURE, cap=100)
    change = change_at(terms, now)
    after = cancel(DEPARTURE + timedelta(days=28), cap=change.refund_cap_percent)

    assert before.amount_cents == after.amount_cents == 5_000
    assert "REFUND-CAP" in after.policy_ids


@pytest.mark.parametrize(
    ("terms", "hours", "cap", "new_cap", "cites_cap"),
    [
        pytest.param(standard(100), 168, 100, 100, False, id="first tier"),
        pytest.param(standard(100), 72, 100, 50, True, id="second tier"),
        pytest.param(standard(100), 168, 50, 50, True, id="earlier cap stays"),
        pytest.param(non_refundable(), 72, 100, 0, False, id="nothing to limit"),
    ],
)
def test_customer_change_sets_the_cap(terms, hours, cap, new_cap, cites_cap):
    change = change_at(terms, DEPARTURE - timedelta(hours=hours), cap=cap)

    assert change.refund_cap_percent == new_cap
    assert ("REFUND-CAP" in change.policy_ids) == cites_cap


def test_late_refund_can_become_the_cap():
    # The change deadline is later than the only refund deadline.
    terms = BookingTerms(
        refund_tiers=(RefundTier(100, 72),),
        date_change=DateChangeTerms(10, 24),
        no_show_percent=50,
    )
    change = change_at(terms, DEPARTURE - timedelta(hours=48))

    assert change.refund_cap_percent == 50


@pytest.mark.parametrize("cap", [50, 100])
def test_operator_change_keeps_the_cap(cap):
    change = change_at(standard(100), DEPARTURE, operator_cancelled=True, cap=cap)

    assert change.refund_cap_percent == cap


def test_rejects_impossible_cap():
    with pytest.raises(ValueError, match="Refund cap"):
        change_at(standard(50), DEPARTURE, cap=49, operator_cancelled=True)


def test_no_refund_but_date_change_allowed():
    now = DEPARTURE - timedelta(hours=100)
    refund = calculate_refund(
        PRICE,
        non_refundable(),
        DEPARTURE,
        now,
        operator_cancelled=False,
        no_show=False,
        refund_cap_percent=100,
    )
    change = change_at(non_refundable(), now)

    assert refund.amount_cents == 0
    assert change.allowed
    assert change.fee_cents == 2_000


def test_booking_without_date_changes():
    change = change_at(NO_CHANGES, DEPARTURE - timedelta(days=30))

    assert not change.allowed
    assert change.denial == Denial.NOT_IN_TERMS
    assert change.fee_cents is None
    assert change.policy_ids == ("DATE-CHANGE",)


@pytest.mark.parametrize("terms", [NO_CHANGES, non_refundable()])
@pytest.mark.parametrize("no_show", [False, True])
def test_operator_cancellation_makes_the_change_free(terms, no_show):
    change = change_at(
        terms, DEPARTURE + SECOND, operator_cancelled=True, no_show=no_show
    )

    assert change.allowed
    assert change.fee_cents == 0
    assert change.policy_ids == ("OPERATOR-CANCELLATION", "DATE-CHANGE")


def test_no_show_cannot_change():
    # A deadline of 0 hours is still open at departure, so only the no-show denies it.
    terms = BookingTerms(
        refund_tiers=(), date_change=DateChangeTerms(0, 0), no_show_percent=100
    )
    assert change_at(terms, DEPARTURE).allowed

    change = change_at(terms, DEPARTURE, no_show=True)
    assert change.denial == Denial.NO_SHOW
    assert change.policy_ids == ("NO-SHOW",)


def test_rejects_no_show_before_departure():
    with pytest.raises(ValueError, match="before departure"):
        change_at(flexible(100), DEPARTURE - SECOND, no_show=True)


@pytest.mark.parametrize(
    ("price", "fee"),
    [
        pytest.param(1_005, 100, id="half a cent goes down"),
        pytest.param(1_006, 101, id="0.60 goes up"),
        pytest.param(1_004, 100, id="0.40 goes down"),
    ],
)
def test_rounds_the_fee(price, fee):
    change = change_at(standard(100), DEPARTURE - timedelta(days=30), price=price)

    assert change.fee_cents == fee
    assert change.policy_ids == ("DATE-CHANGE", "DEADLINES", "ROUNDING")
    assert set(change.policy_ids) <= set(load_policies())


def test_rejects_negative_price():
    with pytest.raises(ValueError, match="negative"):
        change_at(flexible(100), DEPARTURE, price=-1)


def test_rejects_naive_datetimes():
    with pytest.raises(ValueError, match="timezone-aware"):
        change_at(flexible(100), DEPARTURE.replace(tzinfo=None))
