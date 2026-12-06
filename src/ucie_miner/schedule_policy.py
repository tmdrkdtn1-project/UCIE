"""Stage-3 bounded scheduling policy, offline only.

This module prepares next-run decisions; it never registers a task or sleeps.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .core import MiningError

INTERVAL = timedelta(minutes=10)
# The 10-minute OS trigger is scheduled on a fixed wall-clock boundary; a prior
# collector may start seconds later. Permit bounded trigger jitter without
# skipping the next 10-minute slot. The OS single-instance lock still applies.
SUCCESS_TRIGGER_JITTER = timedelta(seconds=30)
# A failed cycle can finish a few seconds after its fixed 10-minute trigger.
# Accept only a narrow 15-second skew at the capped 60-minute failure backoff interval.
FAILURE_TRIGGER_JITTER = timedelta(seconds=15)
MAX_FAILURES = 6
ALLOWED_EFFECTIVE_INTERVAL_MINUTES = frozenset((10, 60))


def next_cycle(last_finished: datetime | None, *, now: datetime,
               consecutive_failures: int = 0,
               last_started: datetime | None = None,
               effective_interval_minutes: int = 10) -> dict:
    """10-minute policy, optionally a 60-minute effective collection cadence.

    Windows Task Scheduler fires at the previous scheduled START + 10 minutes.
    Gating from FINISH + 10 minutes skips alternate slots after even an 8-second
    successful run. Bound normal trigger/start skew to 30 seconds, while
    permitting only 15 seconds of skew at the capped 60-minute failed retry.
    The OS lock prevents overlaps; no retry may be due before last finish.
    Older receipts lacking a start timestamp preserve their old policy.
    """
    if (type(effective_interval_minutes) is not int
            or effective_interval_minutes not in ALLOWED_EFFECTIVE_INTERVAL_MINUTES):
        raise MiningError("only 10 or 60 minute effective interval permitted")
    effective_interval = timedelta(minutes=effective_interval_minutes)
    if now.tzinfo is None or now.utcoffset() != timedelta(0):
        raise MiningError("UTC-aware clock required")
    if type(consecutive_failures) is not int or not 0 <= consecutive_failures <= MAX_FAILURES:
        raise MiningError("failure counter outside bounds")
    if last_finished is None:
        if last_started is not None:
            raise MiningError("start timestamp without prior completion")
        return {"decision": "DUE", "retry_after_seconds": 0}
    if last_finished.tzinfo is None or last_finished.utcoffset() != timedelta(0):
        raise MiningError("UTC-aware prior completion required")
    if last_finished > now:
        raise MiningError("future prior completion")
    if last_started is not None:
        if (last_started.tzinfo is None
                or last_started.utcoffset() != timedelta(0)
                or last_started > last_finished):
            raise MiningError("invalid prior start/completion ordering")
    if consecutive_failures == 0 and last_started is not None:
        due_at = max(last_started + effective_interval - SUCCESS_TRIGGER_JITTER,
                     last_finished)
    else:
        delay = INTERVAL if consecutive_failures == 0 else timedelta(
            minutes=min(60, 2 ** consecutive_failures))
        # Default 10-minute backoff stays byte-for-byte equivalent.
        # Explicit hourly collection cannot be retried every 10 minutes.
        if effective_interval_minutes == 60:
            delay = max(effective_interval, delay)
        due_at = last_finished + delay
        if (consecutive_failures > 0 and last_started is not None
                and delay == timedelta(minutes=60)):
            # Never overlap the previous execution. No grace for short
            # backoffs or legacy receipts without an authenticated start.
            due_at = max(last_finished, due_at - FAILURE_TRIGGER_JITTER)
    # Integer ceiling: flooring a positive subsecond delay incorrectly reports DUE.
    # Negated timedelta floor division avoids floating-point rounding at boundaries.
    seconds = max(0, -(-(due_at - now) // timedelta(seconds=1)))
    return {"decision": "DUE" if seconds == 0 else "WAIT",
            "retry_after_seconds": seconds}
