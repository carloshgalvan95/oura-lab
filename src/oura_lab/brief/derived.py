"""Pure helpers for optional snapshot fields.

These functions do not read the warehouse and do not change ``brief --out``.
The base band uses the same location and scale as ``indices.robust_z``.
A night mode uses the same edges as ``decide_verdict``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date

from oura_lab.brief.frame import BriefError
from oura_lab.brief.indices import EWMA_ALPHA, MAD_SCALE, median
from oura_lab.brief.verdict import PUSH_AT, RECOVER_AT
from oura_lab.stats import ewma, theil_sen

BASE_BAND_MIN_PRESENT = 14
WEEKDAY_COUNT = 7


def base_band(
    values: Sequence[float | None],
    *,
    floor: float,
) -> tuple[float, float] | None:
    """Return a descriptive band, or None when fewer than 14 values are present.

    The center is the median of the present values. The half width is
    ``1.4826 * MAD``, and it is never below ``floor``.

    Args:
        values: The line series. None is missing.
        floor: Positive minimum half width.

    Returns:
        ``(base_low, base_high)``, or None when the band is omitted.

    Raises:
        BriefError: When ``floor`` is not a positive finite number.
    """
    if isinstance(floor, bool) or not isinstance(floor, int | float):
        raise BriefError("base band floor must be a positive number")
    limit = float(floor)
    if not math.isfinite(limit) or limit <= 0.0:
        raise BriefError("base band floor must be a positive number")
    present = [float(item) for item in values if item is not None]
    if len(present) < BASE_BAND_MIN_PRESENT:
        return None
    center = median(present)
    mad = median([abs(item - center) for item in present])
    half = max(MAD_SCALE * mad, limit)
    return center - half, center + half


def cumulative_sum(values: Sequence[float | None]) -> list[float | None]:
    """Return the running sum. A missing night keeps the previous total.

    Args:
        values: The series. None is missing.

    Returns:
        One total per input. Leading missing nights stay None.
    """
    total = 0.0
    seen = False
    totals: list[float | None] = []
    for item in values:
        if item is None:
            totals.append(total if seen else None)
            continue
        total += float(item)
        seen = True
        totals.append(total)
    return totals


def weekday_mean_and_n(
    days: Sequence[str],
    values: Sequence[float | None],
) -> tuple[list[float | None], list[int]]:
    """Return Monday-first means and counts.

    Index 0 is Monday and index 6 is Sunday, the same numbering as the
    engine config.

    Args:
        days: ISO dates, one per value.
        values: The series. None is missing and is not counted.

    Returns:
        Seven means and seven counts. A weekday with n 0 has mean None.

    Raises:
        BriefError: When the lengths differ or a day is not an ISO date.
    """
    if len(days) != len(values):
        raise BriefError("weekday stats need one day per value")
    sums = [0.0] * WEEKDAY_COUNT
    counts = [0] * WEEKDAY_COUNT
    for day_text, item in zip(days, values, strict=True):
        if item is None:
            continue
        try:
            index = date.fromisoformat(day_text).weekday()
        except ValueError:
            raise BriefError("weekday stats need ISO dates") from None
        sums[index] += float(item)
        counts[index] += 1
    means: list[float | None] = []
    for index, count in enumerate(counts):
        means.append(None if count == 0 else sums[index] / count)
    return means, counts


def day_mode(value: float | None, *, adverse: bool) -> str | None:
    """Return the zone for one night, using the verdict edges.

    Args:
        value: The night's index. None stays missing.
        adverse: True when that night has an adverse anomaly.

    Returns:
        ``recover``, ``push``, ``hold``, or None.
    """
    if value is None:
        return None
    if float(value) >= RECOVER_AT or adverse:
        return "recover"
    if float(value) <= PUSH_AT:
        return "push"
    return "hold"


def series_modes(
    values: Sequence[float | None],
    adverse: Sequence[bool] | None = None,
) -> list[str | None]:
    """Return one mode per night.

    Args:
        values: The index series.
        adverse: One flag per night. Missing means no adverse anomaly.

    Returns:
        Modes aligned with ``values``.

    Raises:
        BriefError: When ``adverse`` has a different length.
    """
    flags = [False] * len(values) if adverse is None else list(adverse)
    if len(flags) != len(values):
        raise BriefError("modes need one adverse flag per value")
    return [day_mode(item, adverse=flag) for item, flag in zip(values, flags, strict=True)]


def aligned_ewma(values: Sequence[float | None], alpha: float = EWMA_ALPHA) -> list[float | None]:
    """Return an EWMA aligned with ``values``. Missing inputs stay missing.

    Args:
        values: The series. None is missing and is not treated as zero.
        alpha: Weight on the new present value.

    Returns:
        One value per input.
    """
    present = [float(item) for item in values if item is not None]
    if not present:
        return [None for _ in values]
    smoothed = ewma(present, alpha).values
    aligned: list[float | None] = []
    cursor = 0
    for item in values:
        if item is None:
            aligned.append(None)
            continue
        aligned.append(smoothed[cursor])
        cursor += 1
    return aligned


def theil_sen_anchor(
    days: Sequence[str],
    values: Sequence[float | None],
) -> tuple[str, float] | None:
    """Return the point where the Theil-Sen line meets the last present day.

    ``x`` is the index in ``days``. The anchor is the intercept plus the slope
    times that last index.

    Args:
        days: ISO dates.
        values: Kilograms. None is missing.

    Returns:
        ``(anchor_day, anchor_kg)``, or None when a line cannot be fit.

    Raises:
        BriefError: When the lengths differ.
    """
    if len(days) != len(values):
        raise BriefError("anchor needs one day per value")
    pairs = [(index, float(item)) for index, item in enumerate(values) if item is not None]
    if len(pairs) < 2:
        return None
    fit = theil_sen([float(index) for index, _ in pairs], [item for _, item in pairs])
    if fit.slope is None or fit.intercept is None:
        return None
    last_index, _last_value = pairs[-1]
    kilograms = fit.intercept + fit.slope * float(last_index)
    return days[last_index], kilograms


def window_dates(days: Sequence[str]) -> tuple[str, str] | None:
    """Return the first and last day of a non-empty window.

    Args:
        days: ISO dates.

    Returns:
        ``(window_start, window_end)``, or None when ``days`` is empty.
    """
    if not days:
        return None
    return days[0], days[-1]


def stacked_total(series: Sequence[Sequence[float | None]]) -> list[float | None]:
    """Return the nightly sum of the present band values.

    Args:
        series: One values array per band. They share a length.

    Returns:
        One total per night. A night with no present band is None.

    Raises:
        BriefError: When the bands have different lengths.
    """
    if not series:
        return []
    width = len(series[0])
    if any(len(band) != width for band in series):
        raise BriefError("stacked total needs equal band lengths")
    totals: list[float | None] = []
    for index in range(width):
        present: list[float] = []
        for band in series:
            item = band[index]
            if item is not None:
                present.append(float(item))
        totals.append(None if not present else sum(present))
    return totals


def endpoint_regime(values: Sequence[float | None]) -> dict[str, object] | None:
    """Return a fixture regime mark from the first and last present values.

    This is the snapshot shape ``{dir, i}``. It is not the engine CUSUM.

    Args:
        values: The series. None is missing.

    Returns:
        ``dir`` and ``i``, or None when fewer than two values are present.
    """
    present = [(index, float(item)) for index, item in enumerate(values) if item is not None]
    if len(present) < 2:
        return None
    last_index, last_value = present[-1]
    direction = "up" if last_value >= present[0][1] else "down"
    return {"dir": direction, "i": last_index}
