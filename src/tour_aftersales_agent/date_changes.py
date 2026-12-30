"""Date change eligibility and fee. The current time is always a parameter."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from tour_aftersales_agent.deadlines import is_on_time, to_utc
from tour_aftersales_agent.refunds import calculate_refund
from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms


class Denial(StrEnum):
    NO_SHOW = "no_show"
    NOT_IN_TERMS = "not_in_terms"
    DEADLINE_PASSED = "deadline_passed"


@dataclass(frozen=True)
class DateChange:
    # Why the change is not allowed. None if it is allowed.
    denial: Denial | None
    # None if the change is not allowed, so that it is never read as free.
    fee_cents: int | None
    # The cap on later refunds to store with the change. None if it is not allowed.
    refund_cap_percent: int | None
    # The booking term applied. None if the decision does not come from it.
    term: DateChangeTerms | None
    policy_ids: tuple[str, ...]

    @property
    def allowed(self) -> bool:
        return self.denial is None


def calculate_date_change(
    price_cents: int,
    terms: BookingTerms,
    departure_at: datetime,
    now: datetime,
    *,
    operator_cancelled: bool,
    no_show: bool,
    refund_cap_percent: int,
) -> DateChange:
    """Return whether one passenger can change the date now, and the fee.

    It follows the same precedence as refunds. It does not check the new departure.
    `refund_cap_percent` is the cap stored by earlier date changes, or 100 if there
    are none.

    Raise ValueError for a no-show before departure.
    """
    if price_cents < 0:
        raise ValueError("Price cannot be negative")
    terms.check_refund_cap(refund_cap_percent)
    departure_at, now = to_utc(departure_at), to_utc(now)

    if operator_cancelled:
        # The customer did not choose this change, so the cap stays as it was.
        policy_ids = ("OPERATOR-CANCELLATION", "DATE-CHANGE")
        return DateChange(None, 0, refund_cap_percent, None, policy_ids)

    if no_show:
        if now < departure_at:
            raise ValueError("A no-show cannot happen before departure")
        return DateChange(Denial.NO_SHOW, None, None, None, ("NO-SHOW",))

    term = terms.date_change
    if term is None:
        return DateChange(Denial.NOT_IN_TERMS, None, None, None, ("DATE-CHANGE",))

    policy_ids = ("DATE-CHANGE", "DEADLINES")
    if not is_on_time(now, departure_at, term.hours_before):
        return DateChange(Denial.DEADLINE_PASSED, None, None, term, policy_ids)

    # What the customer would get by cancelling now, including any earlier cap.
    new_cap = calculate_refund(
        price_cents,
        terms,
        departure_at,
        now,
        operator_cancelled=False,
        no_show=False,
        refund_cap_percent=refund_cap_percent,
    ).percent
    if terms.refund_tiers and new_cap < terms.refund_tiers[0].percent:
        policy_ids += ("REFUND-CAP",)

    # Integer arithmetic: adding 49 before dividing rounds half a cent down.
    fee_cents = (price_cents * term.fee_percent + 49) // 100
    if price_cents * term.fee_percent % 100:
        policy_ids += ("ROUNDING",)
    return DateChange(None, fee_cents, new_cap, term, policy_ids)
