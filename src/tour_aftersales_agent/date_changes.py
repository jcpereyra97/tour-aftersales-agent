"""Date change eligibility and fee. The current time is always a parameter."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from tour_aftersales_agent.deadlines import is_on_time, to_utc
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
) -> DateChange:
    """Return whether one passenger can change the date now, and the fee.

    It follows the same precedence as refunds. It does not check the new departure.

    Raise ValueError for a no-show before departure.
    """
    if price_cents < 0:
        raise ValueError("Price cannot be negative")
    departure_at, now = to_utc(departure_at), to_utc(now)

    if operator_cancelled:
        return DateChange(None, 0, None, ("OPERATOR-CANCELLATION", "DATE-CHANGE"))

    if no_show:
        if now < departure_at:
            raise ValueError("A no-show cannot happen before departure")
        return DateChange(Denial.NO_SHOW, None, None, ("NO-SHOW",))

    term = terms.date_change
    if term is None:
        return DateChange(Denial.NOT_IN_TERMS, None, None, ("DATE-CHANGE",))

    policy_ids = ("DATE-CHANGE", "DEADLINES")
    if not is_on_time(now, departure_at, term.hours_before):
        return DateChange(Denial.DEADLINE_PASSED, None, term, policy_ids)

    # Integer arithmetic: adding 49 before dividing rounds half a cent down.
    fee_cents = (price_cents * term.fee_percent + 49) // 100
    if price_cents * term.fee_percent % 100:
        policy_ids += ("ROUNDING",)
    return DateChange(None, fee_cents, term, policy_ids)
