"""Templates for creating example bookings.

Calculations never read these. They read the terms stored in the booking.
"""

from tour_aftersales_agent.terms import BookingTerms, DateChangeTerms, RefundTier


def flexible(no_show_percent: int) -> BookingTerms:
    return BookingTerms(
        refund_tiers=(RefundTier(percent=100, hours_before=24),),
        date_change=DateChangeTerms(fee_percent=0, hours_before=24),
        no_show_percent=no_show_percent,
    )


def standard(no_show_percent: int) -> BookingTerms:
    return BookingTerms(
        refund_tiers=(
            RefundTier(percent=100, hours_before=7 * 24),
            RefundTier(percent=50, hours_before=48),
        ),
        date_change=DateChangeTerms(fee_percent=10, hours_before=48),
        no_show_percent=no_show_percent,
    )


def non_refundable() -> BookingTerms:
    return BookingTerms(
        refund_tiers=(),
        date_change=DateChangeTerms(fee_percent=20, hours_before=72),
        no_show_percent=100,
    )
