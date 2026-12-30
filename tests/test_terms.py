import pytest

from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier


def make_terms(*tiers, no_show_percent=100):
    return BookingTerms(
        refund_tiers=tuple(RefundTier(percent, hours) for percent, hours in tiers),
        date_change=DateChangeTerms(fee_percent=10, hours_before=48),
        no_show_percent=no_show_percent,
    )


def test_rejects_tier_below_late_refund():
    with pytest.raises(ValueError, match="less than the late refund"):
        make_terms((100, 72), (30, 24), no_show_percent=50)


def test_accepts_tier_equal_to_late_refund():
    assert make_terms((50, 24), no_show_percent=50).late_percent == 50


def test_accepts_low_tier_when_late_refund_is_zero():
    assert make_terms((30, 24), no_show_percent=100).late_percent == 0


@pytest.mark.parametrize("second_hours", [72, 96])
def test_rejects_tiers_out_of_order(second_hours):
    with pytest.raises(ValueError, match="earliest to latest"):
        make_terms((100, 72), (50, second_hours))


def test_rejects_later_tier_that_pays_more():
    with pytest.raises(ValueError, match="cannot pay more"):
        make_terms((50, 72), (100, 24))


@pytest.mark.parametrize("percent", [0, 49, 75, 101])
def test_rejects_no_show_charge_other_than_50_or_100(percent):
    with pytest.raises(ValueError, match="No-show charge"):
        make_terms(no_show_percent=percent)


@pytest.mark.parametrize("value", [50.0, "50", True])
def test_rejects_values_that_are_not_integers(value):
    with pytest.raises(ValueError, match="whole numbers"):
        RefundTier(value, 24)
    with pytest.raises(ValueError, match="whole numbers"):
        DateChangeTerms(value, 24)
    with pytest.raises(ValueError, match="whole numbers"):
        make_terms(no_show_percent=value)


@pytest.mark.parametrize(("percent", "hours"), [(0, 24), (101, 24), (50, -1)])
def test_rejects_invalid_refund_tier(percent, hours):
    with pytest.raises(ValueError, match="Refund"):
        RefundTier(percent, hours)


@pytest.mark.parametrize(("percent", "hours"), [(-1, 24), (101, 24), (10, -1)])
def test_rejects_invalid_date_change_terms(percent, hours):
    with pytest.raises(ValueError, match="Date change"):
        DateChangeTerms(percent, hours)
