"""Robust z-scores, sleep debt, fatigue, CUSUM, and anomalies.

The series is the valid-night sample, oldest to newest. A missing input
stays missing. Fatigue uses ``stats.ewma`` with alpha 0.4.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

from oura_lab.brief.config import MadFloors
from oura_lab.brief.frame import BriefError, DayRow
from oura_lab.stats import ewma

MAD_SCALE = 1.4826
Z_ANOMALY = 2.0
CUSUM_MIN_N = 7
EWMA_ALPHA = 0.4

Direction = Literal["up", "down"]
MetricName = Literal["hrv", "rhr_min", "temp", "readiness"]


@dataclass(frozen=True, slots=True)
class Anomaly:
    """One point whose absolute robust z-score is greater than 2.

    ``adv`` is true when the sign is the adverse direction: low HRV, high
    resting heart rate, high temperature, or low readiness.
    """

    metric: MetricName
    index: int
    day: date
    z: float
    adv: bool


@dataclass(frozen=True, slots=True)
class Regime:
    """The latest CUSUM crossing of the fatigue series.

    ``index`` is the valid-night index where that side of the CUSUM last
    left zero before it crossed the threshold.
    """

    direction: Direction
    index: int
    day: date


@dataclass(frozen=True, slots=True)
class Indices:
    """Derived series aligned to the valid nights."""

    days: tuple[date, ...]
    hrv_z: tuple[float | None, ...]
    rhr_z: tuple[float | None, ...]
    temp_z: tuple[float | None, ...]
    readiness_z: tuple[float | None, ...]
    debt3: tuple[float | None, ...]
    fatigue: tuple[float, ...]
    ewma: tuple[float, ...]
    regime: Regime | None
    anomalies: tuple[Anomaly, ...]


def robust_z(values: Sequence[float | None], *, floor: float) -> tuple[float | None, ...]:
    """Return robust z-scores for a series.

    Location is the median of the present values. Scale is
    ``1.4826 * MAD``, and it is never below ``floor``.

    Args:
        values: One series. None is missing.
        floor: Positive minimum scale.

    Returns:
        A z-score for each input. Missing inputs stay None.

    Raises:
        BriefError: When ``floor`` is not a positive finite number.
    """
    if isinstance(floor, bool) or not isinstance(floor, int | float):
        raise BriefError("z-score floor must be a positive number")
    limit = float(floor)
    if not math.isfinite(limit) or limit <= 0.0:
        raise BriefError("z-score floor must be a positive number")
    present = [float(item) for item in values if item is not None]
    if not present:
        return tuple(None for _ in values)
    center = median(present)
    mad = median([abs(item - center) for item in present])
    scale = max(MAD_SCALE * mad, limit)
    scored: list[float | None] = []
    for item in values:
        if item is None:
            scored.append(None)
        else:
            scored.append((float(item) - center) / scale)
    return tuple(scored)


def three_day_debt(
    totals: Sequence[float | None],
    targets: Sequence[float],
) -> tuple[float | None, ...]:
    """Return the mean positive sleep shortfall over up to three nights.

    The window is the current night and the two previous positions. Only
    nights with a total are included in the mean.

    Args:
        totals: Total sleep hours. None is missing.
        targets: Target hours for the same positions.

    Returns:
        One debt value per position, or None when the window has no totals.

    Raises:
        BriefError: When the two series differ in length.
    """
    if len(totals) != len(targets):
        raise BriefError("sleep debt inputs must have the same length")
    debts: list[float | None] = []
    for index in range(len(totals)):
        window = range(max(0, index - 2), index + 1)
        parts: list[float] = []
        for pos in window:
            total = totals[pos]
            if total is None:
                continue
            parts.append(max(0.0, targets[pos] - total))
        debts.append(None if not parts else sum(parts) / len(parts))
    return tuple(debts)


def fatigue_values(
    hrv_z: Sequence[float | None],
    rhr_z: Sequence[float | None],
    temp_z: Sequence[float | None],
    readiness_z: Sequence[float | None],
    debt3: Sequence[float | None],
) -> tuple[float | None, ...]:
    """Return the fatigue index for each night.

    The index averages the components that exist: negative HRV z, resting
    heart rate z, the positive part of temperature z, negative readiness z,
    and the clipped three-day debt term.

    Args:
        hrv_z: HRV z-scores.
        rhr_z: Resting heart rate z-scores.
        temp_z: Temperature z-scores.
        readiness_z: Readiness z-scores.
        debt3: Three-day sleep debt.

    Returns:
        One fatigue value per night, or None when no component exists.

    Raises:
        BriefError: When the series lengths differ.
    """
    width = len(hrv_z)
    if not (len(rhr_z) == len(temp_z) == len(readiness_z) == len(debt3) == width):
        raise BriefError("fatigue inputs must have the same length")
    values: list[float | None] = []
    for index in range(width):
        parts: list[float] = []
        hrv = hrv_z[index]
        rhr = rhr_z[index]
        temp = temp_z[index]
        readiness = readiness_z[index]
        debt = debt3[index]
        if hrv is not None:
            parts.append(-float(hrv))
        if rhr is not None:
            parts.append(float(rhr))
        if temp is not None:
            parts.append(max(0.0, float(temp)))
        if readiness is not None:
            parts.append(-float(readiness))
        if debt is not None:
            parts.append(_clip(float(debt) / 1.5 - 0.5, -1.0, 3.0))
        values.append(None if not parts else sum(parts) / len(parts))
    return tuple(values)


def cusum_shift(values: Sequence[float]) -> tuple[Direction, int] | None:
    """Return the latest two-sided CUSUM crossing, if one exists.

    Fewer than 7 values returns None. The centre is the median of the first
    ``max(5, n // 2)`` points. The slack and the threshold use the sample
    standard deviation, floored at 0.3. A sustained shift keeps the onset
    at the index where that side last left zero.

    Args:
        values: Fatigue values, oldest first, with no gaps.

    Returns:
        The direction and the onset index, or None.
    """
    count = len(values)
    if count < CUSUM_MIN_N:
        return None
    head = list(values[: max(5, count // 2)])
    center = median(head)
    scale = max(sample_sd(values), 0.3)
    slack = 0.5 * scale
    limit = 3.0 * scale
    positive = 0.0
    negative = 0.0
    positive_onset: int | None = None
    negative_onset: int | None = None
    last: tuple[Direction, int] | None = None
    for index, value in enumerate(values):
        deviation = value - center
        previous_positive = positive
        previous_negative = negative
        positive = max(0.0, positive + deviation - slack)
        negative = max(0.0, negative - deviation - slack)
        if previous_positive == 0.0 and positive > 0.0:
            positive_onset = index
        if previous_negative == 0.0 and negative > 0.0:
            negative_onset = index
        if positive >= limit and positive_onset is not None:
            last = ("up", positive_onset)
        if negative >= limit and negative_onset is not None:
            last = ("down", negative_onset)
    return last


def compute_indices(rows: Sequence[DayRow], floors: MadFloors) -> Indices:
    """Compute the derived series for the valid nights.

    Args:
        rows: Valid nights, oldest first.
        floors: Minimum z-score scales.

    Returns:
        Z-scores, debt, fatigue, the EWMA, any regime, and anomalies.

    Raises:
        BriefError: When a valid night has no fatigue value.
    """
    days = tuple(row.day for row in rows)
    hrv_z = robust_z(tuple(row.hrv for row in rows), floor=floors.hrv)
    rhr_z = robust_z(tuple(row.rhr_min for row in rows), floor=floors.rhr_min)
    temp_z = robust_z(tuple(row.temp for row in rows), floor=floors.temp)
    readiness_z = robust_z(tuple(row.readiness for row in rows), floor=floors.readiness)
    debt3 = three_day_debt(
        tuple(row.total_h for row in rows),
        tuple(row.target_h for row in rows),
    )
    fatigue_or_missing = fatigue_values(hrv_z, rhr_z, temp_z, readiness_z, debt3)
    if any(item is None for item in fatigue_or_missing):
        raise BriefError("fatigue index is missing for a valid night")
    fatigue = tuple(float(item) for item in fatigue_or_missing if item is not None)
    smoothed = ewma(fatigue, EWMA_ALPHA)
    shift = cusum_shift(fatigue)
    regime = None if shift is None else Regime(shift[0], shift[1], days[shift[1]])
    anomalies = _anomalies(days, hrv_z, rhr_z, temp_z, readiness_z)
    return Indices(
        days=days,
        hrv_z=hrv_z,
        rhr_z=rhr_z,
        temp_z=temp_z,
        readiness_z=readiness_z,
        debt3=debt3,
        fatigue=fatigue,
        ewma=smoothed.values,
        regime=regime,
        anomalies=anomalies,
    )


def median(values: Sequence[float]) -> float:
    """Return the median. An even count averages the two central values.

    Args:
        values: A non-empty series of numbers.

    Returns:
        The median.

    Raises:
        BriefError: When ``values`` is empty.
    """
    if not values:
        raise BriefError("median of an empty series")
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def sample_sd(values: Sequence[float]) -> float:
    """Return the sample standard deviation.

    Args:
        values: The series. Fewer than 2 values returns 0.

    Returns:
        The sample standard deviation.
    """
    count = len(values)
    if count < 2:
        return 0.0
    center = sum(values) / count
    variance = sum((item - center) ** 2 for item in values) / (count - 1)
    return math.sqrt(variance)


def _anomalies(
    days: Sequence[date],
    hrv_z: Sequence[float | None],
    rhr_z: Sequence[float | None],
    temp_z: Sequence[float | None],
    readiness_z: Sequence[float | None],
) -> tuple[Anomaly, ...]:
    series: tuple[tuple[MetricName, Sequence[float | None]], ...] = (
        ("hrv", hrv_z),
        ("rhr_min", rhr_z),
        ("temp", temp_z),
        ("readiness", readiness_z),
    )
    found: list[Anomaly] = []
    for metric, values in series:
        for index, value in enumerate(values):
            if value is None or abs(value) <= Z_ANOMALY:
                continue
            found.append(
                Anomaly(
                    metric=metric,
                    index=index,
                    day=days[index],
                    z=value,
                    adv=_adverse(metric, value),
                )
            )
    return tuple(found)


def _adverse(metric: MetricName, value: float) -> bool:
    if metric in {"hrv", "readiness"}:
        return value < 0.0
    return value > 0.0


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))
