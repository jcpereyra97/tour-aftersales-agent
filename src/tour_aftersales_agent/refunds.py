"""Refund calculation. Pure functions: the current time is always a parameter."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from tour_aftersales_agent.deadlines import is_on_time, to_utc
from tour_aftersales_agent.terms import BookingTerms, RefundTier


class Cause(StrEnum):
    OPERATOR_CANCELLATION = "operator_cancellation"
    NO_SHOW = "no_show"
    CUSTOMER_CANCELLATION = "customer_cancellation"


@dataclass(frozen=True)
class Refund:
    amount_cents: int
    percent: int
    cause: Cause
    # The refund tier applied. None if the refund does not come from a tier.
    tier: RefundTier | None
    policy_ids: tuple[str, ...]


def calculate_refund(
    price_cents: int,
    terms: BookingTerms,
    departure_at: datetime,
    now: datetime,
    *,
    operator_cancelled: bool,
    no_show: bool,
    refund_cap_percent: int,
) -> Refund:
    """Return the refund for one passenger.

    The cause is derived from recorded facts, in order of precedence: the operator
    cancelled the departure, the passenger did not show up, the customer cancels now.

    `refund_cap_percent` is the cap stored by earlier date changes, or 100 if there
    are none. It only limits refund tiers: the late refund is never above a valid cap.

    Raise ValueError if the facts allow no refund calculation: a no-show before
    departure, or a customer cancellation after it.
    """
    if price_cents < 0:
        raise ValueError("Price cannot be negative")
    terms.check_refund_cap(refund_cap_percent)
    departure_at, now = to_utc(departure_at), to_utc(now)

    if operator_cancelled:
        return _refund(
            price_cents, 100, Cause.OPERATOR_CANCELLATION, ["OPERATOR-CANCELLATION"]
        )

    if no_show:
        if now < departure_at:
            raise ValueError("A no-show cannot happen before departure")
        return _refund(price_cents, terms.late_percent, Cause.NO_SHOW, ["NO-SHOW"])

    if now > departure_at:
        raise ValueError("The departure has already passed")
    policy_ids = ["DEADLINES"] if terms.refund_tiers else []
    tier = _open_tier(terms, departure_at, now)
    if tier is None:
        percent = terms.late_percent
        policy_ids.append("LATE-REFUND")
    else:
        percent = min(tier.percent, refund_cap_percent)
        if percent < tier.percent:
            policy_ids.append("REFUND-CAP")
    return _refund(price_cents, percent, Cause.CUSTOMER_CANCELLATION, policy_ids, tier)


def _refund(
    price_cents: int,
    percent: int,
    cause: Cause,
    policy_ids: list[str],
    tier: RefundTier | None = None,
) -> Refund:
    # Integer arithmetic: adding 50 before dividing rounds half a cent up.
    amount_cents = (price_cents * percent + 50) // 100
    rounding = ["ROUNDING"] if price_cents * percent % 100 else []
    return Refund(amount_cents, percent, cause, tier, (*policy_ids, *rounding))


def _open_tier(
    terms: BookingTerms, departure_at: datetime, now: datetime
) -> RefundTier | None:
    """Return the first tier whose deadline has not passed."""
    for tier in terms.refund_tiers:
        if is_on_time(now, departure_at, tier.hours_before):
            return tier
    return None
