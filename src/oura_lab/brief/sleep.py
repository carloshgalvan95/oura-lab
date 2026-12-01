"""Sleep balance, bedtime regularity, and stress balance.

Gaps are ``total sleep minus the configured target`` on valid nights.
A night meets the target when the gap is at least -0.05 hours. Language
around these figures stays descriptive.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from oura_lab.brief.frame import DayRow
from oura_lab.brief.indices import median, sample_sd

_MET_GAP = -0.05


@dataclass(frozen=True, slots=True)
class SleepBalance:
    """Cumulative sleep gap against the weekday and weekend targets."""

    days: tuple[date, ...]
    gap_h: tuple[float | None, ...]
    cumulative_h: tuple[float | None, ...]
    weekday_net_h: float
    weekend_net_h: float
    weekday_met: int
    weekend_met: int
    weekday_nights: int
    weekend_nights: int


@dataclass(frozen=True, slots=True)
class Regularity:
    """Bedtime and wake spread, plus social jet lag in minutes.

    ``days`` are the valid nights, oldest first, aligned with ``bed_min``
    and ``wake_min``. Social jet lag is the absolute difference between the
    median weekend mid-sleep and the median weekday mid-sleep. It is None
    when either side has no mid-sleep.
    """

    days: tuple[date, ...]
    bed_min: tuple[float | None, ...]
    wake_min: tuple[float | None, ...]
    bed_sd_min: float | None
    wake_sd_min: float | None
    bed_median_min: float | None
    wake_median_min: float | None
    social_jet_lag_min: float | None


@dataclass(frozen=True, slots=True)
class StressBalance:
    """Days where stress minutes are usable, oldest first."""

    days: tuple[date, ...]
    stress_min: tuple[float, ...]
    recovery_min: tuple[float | None, ...]
    balance: tuple[float | None, ...]


def sleep_balance(rows: Sequence[DayRow]) -> SleepBalance:
    """Summarize sleep gaps on the valid nights.

    Args:
        rows: Valid nights, oldest first.

    Returns:
        Per-night gaps, the cumulative sum, and weekday and weekend nets.
    """
    gaps: list[float | None] = []
    cumulative: list[float | None] = []
    running = 0.0
    weekday_net = 0.0
    weekend_net = 0.0
    weekday_met = 0
    weekend_met = 0
    weekday_nights = 0
    weekend_nights = 0
    for row in rows:
        weekend = row.day.weekday() >= 5
        if weekend:
            weekend_nights += 1
        else:
            weekday_nights += 1
        if row.total_h is None:
            gaps.append(None)
            cumulative.append(None)
            continue
        gap = row.total_h - row.target_h
        gaps.append(gap)
        running += gap
        cumulative.append(running)
        if weekend:
            weekend_net += gap
            if gap >= _MET_GAP:
                weekend_met += 1
        else:
            weekday_net += gap
            if gap >= _MET_GAP:
                weekday_met += 1
    return SleepBalance(
        days=tuple(row.day for row in rows),
        gap_h=tuple(gaps),
        cumulative_h=tuple(cumulative),
        weekday_net_h=weekday_net,
        weekend_net_h=weekend_net,
        weekday_met=weekday_met,
        weekend_met=weekend_met,
        weekday_nights=weekday_nights,
        weekend_nights=weekend_nights,
    )


def sleep_regularity(rows: Sequence[DayRow]) -> Regularity:
    """Summarize bedtime, wake time, and social jet lag.

    Args:
        rows: Valid nights, oldest first.

    Returns:
        The night dates, the raw minute lists, their sample spread, and
        social jet lag.
    """
    beds = tuple(row.bed_min for row in rows)
    wakes = tuple(row.wake_min for row in rows)
    mid_weekday: list[float] = []
    mid_weekend: list[float] = []
    for row in rows:
        mid = _mid_sleep(row)
        if mid is None:
            continue
        if row.day.weekday() >= 5:
            mid_weekend.append(mid)
        else:
            mid_weekday.append(mid)
    jet: float | None = None
    if mid_weekday and mid_weekend:
        jet = abs(median(mid_weekend) - median(mid_weekday))
    return Regularity(
        days=tuple(row.day for row in rows),
        bed_min=beds,
        wake_min=wakes,
        bed_sd_min=_spread(beds),
        wake_sd_min=_spread(wakes),
        bed_median_min=_center(beds),
        wake_median_min=_center(wakes),
        social_jet_lag_min=jet,
    )


def stress_balance(rows: Sequence[DayRow]) -> StressBalance:
    """Collect stress-minus-recovery on days where stress is usable.

    Args:
        rows: Every frame day, not only valid nights.

    Returns:
        The usable stress days. The lists are empty when none exist.
    """
    days: list[date] = []
    stress: list[float] = []
    recovery: list[float | None] = []
    balance: list[float | None] = []
    for row in rows:
        if not row.stress_ok or row.stress_high_min is None:
            continue
        days.append(row.day)
        stress.append(row.stress_high_min)
        recovery.append(row.recovery_high_min)
        balance.append(row.stress_bal)
    return StressBalance(
        days=tuple(days),
        stress_min=tuple(stress),
        recovery_min=tuple(recovery),
        balance=tuple(balance),
    )


def _mid_sleep(row: DayRow) -> float | None:
    start = row.bedtime_start
    end = row.bedtime_end
    if row.bed_min is None or start is None or end is None:
        return None
    duration = _elapsed_seconds(start, end)
    if duration is None or duration < 0.0:
        return None
    return (row.bed_min + 18 * 60 + duration / 120.0) % 1440


def _elapsed_seconds(start: datetime, end: datetime) -> float | None:
    try:
        return (end - start).total_seconds()
    except TypeError:
        return None


def _present(values: Sequence[float | None]) -> list[float]:
    return [float(item) for item in values if item is not None]


def _spread(values: Sequence[float | None]) -> float | None:
    present = _present(values)
    if len(present) < 2:
        return None
    return sample_sd(present)


def _center(values: Sequence[float | None]) -> float | None:
    present = _present(values)
    if not present:
        return None
    return median(present)
