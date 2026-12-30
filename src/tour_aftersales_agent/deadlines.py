"""Deadlines counted in real hours before departure."""

from datetime import UTC, datetime, timedelta


def to_utc(value: datetime) -> datetime:
    """Convert to UTC, so that subtracting hours is right across clock changes."""
    if value.utcoffset() is None:
        raise ValueError("Datetimes must be timezone-aware")
    return value.astimezone(UTC)


def is_on_time(now: datetime, departure_at: datetime, hours_before: int) -> bool:
    """Return whether the deadline has not passed yet. Deadlines are inclusive."""
    return to_utc(now) <= to_utc(departure_at) - timedelta(hours=hours_before)
