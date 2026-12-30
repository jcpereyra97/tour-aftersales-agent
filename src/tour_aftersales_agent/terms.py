"""Terms that belong to each booking."""

from dataclasses import dataclass
from itertools import pairwise


def _require_integers(*values: int) -> None:
    """Terms are read from JSON, where 50.0 or "50" could replace 50 unnoticed."""
    if any(type(value) is not int for value in values):
        raise ValueError("Terms must use whole numbers")


@dataclass(frozen=True)
class RefundTier:
    """Refund this percentage up to this many hours before departure."""

    percent: int
    hours_before: int

    def __post_init__(self) -> None:
        _require_integers(self.percent, self.hours_before)
        if not 1 <= self.percent <= 100:
            raise ValueError("Refund percentage must be between 1 and 100")
        if self.hours_before < 0:
            raise ValueError("Refund deadline cannot be after departure")


@dataclass(frozen=True)
class DateChangeTerms:
    """Charge this fee for a date change up to this many hours before departure."""

    fee_percent: int
    hours_before: int

    def __post_init__(self) -> None:
        _require_integers(self.fee_percent, self.hours_before)
        if not 0 <= self.fee_percent <= 100:
            raise ValueError("Date change fee must be between 0 and 100")
        if self.hours_before < 0:
            raise ValueError("Date change deadline cannot be after departure")


@dataclass(frozen=True)
class BookingTerms:
    """Refund tiers go from the earliest deadline to the latest. They may be empty.

    `date_change` is None if the booking does not allow date changes.
    """

    refund_tiers: tuple[RefundTier, ...]
    date_change: DateChangeTerms | None
    no_show_percent: int

    def __post_init__(self) -> None:
        _require_integers(self.no_show_percent)
        if self.no_show_percent not in (50, 100):
            raise ValueError("No-show charge must be 50 or 100")
        for earlier, later in pairwise(self.refund_tiers):
            if later.hours_before >= earlier.hours_before:
                raise ValueError("Refund tiers must go from earliest to latest")
            if later.percent > earlier.percent:
                raise ValueError("A later refund tier cannot pay more")
        # Percentages never increase, so checking the last tier covers all of them.
        if self.refund_tiers and self.refund_tiers[-1].percent < self.late_percent:
            raise ValueError("A refund tier cannot pay less than the late refund")

    @property
    def late_percent(self) -> int:
        return 100 - self.no_show_percent

    def check_refund_cap(self, percent: int) -> None:
        """Reject a cap that no date change under these terms could have set."""
        if not self.late_percent <= percent <= 100:
            raise ValueError("Refund cap must be between the late refund and 100")
