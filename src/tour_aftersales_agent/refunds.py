"""Refund calculation. Pure functions: the current time is always a parameter."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from tour_aftersales_agent.terms import BookingTerms, RefundTier


@dataclass(frozen=True)
class Refund:
    amount_cents: int
    percent: int
    # The booking term applied, or None if the late refund applied.
    tier: RefundTier | None
    policy_ids: tuple[str, ...]


def refund_customer_cancellation(
    price_cents: int, terms: BookingTerms, departure_at: datetime, now: datetime
) -> Refund:
    """Return the refund for one passenger if the customer cancels now.

    Raise ValueError if the departure has passed: that is not a cancellation.
    """
    if price_cents < 0:
        raise ValueError("Price cannot be negative")
    departure_at, now = _to_utc(departure_at), _to_utc(now)
    if now > departure_at:
        raise ValueError("The departure has already passed")

    policy_ids = ["DEADLINES"] if terms.refund_tiers else []
    tier = _open_tier(terms, departure_at, now)
    if tier is None:
        policy_ids.append("LATE-REFUND")
    percent = terms.late_percent if tier is None else tier.percent

    # Integer arithmetic: adding 50 before dividing rounds half a cent up.
    if price_cents * percent % 100:
        policy_ids.append("ROUNDING")
    amount_cents = (price_cents * percent + 50) // 100
    return Refund(amount_cents, percent, tier, tuple(policy_ids))


def _open_tier(
    terms: BookingTerms, departure_at: datetime, now: datetime
) -> RefundTier | None:
    """Return the first tier whose deadline has not passed. Deadlines are inclusive."""
    for tier in terms.refund_tiers:
        if now <= departure_at - timedelta(hours=tier.hours_before):
            return tier
    return None


def _to_utc(value: datetime) -> datetime:
    """Convert to UTC, so that subtracting hours is right across clock changes."""
    if value.utcoffset() is None:
        raise ValueError("Datetimes must be timezone-aware")
    return value.astimezone(UTC)
