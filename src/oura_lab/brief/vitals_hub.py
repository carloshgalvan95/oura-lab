"""Raw night vitals for the personal hub snapshot (ADR 0020).

The hub reads the primary night of each day with the same selection rule as the brief frame and
the sleep domain, plus the daily readiness temperature fields. It carries facts, not scores: the
average HRV, the lowest heart rate, the average breathing rate, and the temperature deviation of
each night, a descriptive personal range per metric, and the overnight heart rate and HRV curves of
the latest nights. A missing value stays missing and is never replaced by zero.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from statistics import quantiles
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.brief.frame import DayRow
from oura_lab.storage import optional_columns
from oura_lab.validate import EARLY_BELOW

VITALS_DOMAIN_ID = "night_vitals"
HUB_NIGHTS = 90
OVERNIGHT_NIGHTS = 14
OVERNIGHT_STEP_S = 300
OVERNIGHT_MAX_STEPS = 288
HR_RANGE = (20.0, 250.0)
HRV_RANGE = (1.0, 500.0)
_QUARTILES = 4
_SLEEP_VITAL_COLUMNS = ("average_breath", "heart_rate", "hrv")
_CHUNK = 200


@dataclass(frozen=True, slots=True)
class Overnight:
    """One 5 minute series of a night: its first sample time and its samples.

    A sample the ring did not report is None.
    """

    start: datetime
    items: tuple[float | None, ...]


@dataclass(frozen=True, slots=True)
class NightExtras:
    """The vitals of a night that the brief frame does not read."""

    breath: float | None
    heart_rate: Overnight | None
    hrv: Overnight | None


@dataclass(frozen=True, slots=True)
class VitalsExtras:
    """Night extras and temperature trend values, each keyed by day."""

    nights: Mapping[date, NightExtras]
    trend: Mapping[date, float]


def load_vitals_extras(
    connection: duckdb.DuckDBPyConnection,
    rows: Sequence[DayRow],
    timezone: ZoneInfo,
) -> VitalsExtras:
    """Read the breathing rate, the overnight series, and the temperature trend.

    Only the primary night of each of the latest 90 ``rows`` is read, by the record id the frame
    chose. A missing optional column or table leaves that part empty.

    Args:
        connection: An open DuckDB connection. This function only reads.
        rows: Valid nights, oldest first.
        timezone: Zone of the sync, applied to sample times.

    Returns:
        The extras for the nights that have a record.
    """
    latest = list(rows[-HUB_NIGHTS:])
    return VitalsExtras(
        nights=_night_extras(connection, latest, timezone),
        trend=_trend_by_day(connection, {row.day for row in latest}),
    )


def night_vitals_domain(
    rows: Sequence[DayRow],
    extras: VitalsExtras,
) -> dict[str, object] | None:
    """Build the ``domains.night_vitals`` object for the latest nights.

    Args:
        rows: Valid nights, oldest first. Only the latest 90 are carried.
        extras: What ``load_vitals_extras`` read for those nights.

    Returns:
        The domain object, or None when no night carries any vital.
    """
    nights = list(rows[-HUB_NIGHTS:])
    found = [extras.nights.get(row.day) for row in nights]
    hrv = [_round(row.hrv, 1) for row in nights]
    lowest = [_round(row.rhr_min, 1) for row in nights]
    breath = [_round(None if item is None else item.breath, 1) for item in found]
    temp = [_round(row.temp, 2) for row in nights]
    trend = [_round(extras.trend.get(row.day), 2) for row in nights]
    if not any(item is not None for series in (hrv, lowest, breath, temp) for item in series):
        return None
    count = len(nights)
    domain: dict[str, object] = {
        "id": VITALS_DOMAIN_ID,
        "n": count,
        "early": count < EARLY_BELOW,
        "days": [row.day.isoformat() for row in nights],
        "title": "Night vitals",
        "caption": _caption(count),
        "average_hrv_ms": hrv,
        "lowest_hr_bpm": lowest,
        "average_breath": breath,
        "temperature_deviation_c": temp,
    }
    if any(item is not None for item in trend):
        domain["temperature_trend_deviation_c"] = trend
    at = [
        _lowest_at(None if item is None else item.heart_rate, low)
        for item, low in zip(found, lowest, strict=True)
    ]
    if any(item is not None for item in at):
        domain["lowest_hr_at"] = at
    for prefix, series, digits in (
        ("hrv", hrv, 1),
        ("hr", lowest, 1),
        ("breath", breath, 1),
        ("temp", temp, 2),
    ):
        low_edge, high_edge = _band(series, digits)
        domain[f"{prefix}_base_low"] = low_edge
        domain[f"{prefix}_base_high"] = high_edge
    _add_overnight(domain, nights, found)
    return domain


def personal_band(values: Sequence[float | None], digits: int) -> tuple[float, float] | None:
    """The descriptive personal range of a series: its quartiles, from 14 present values.

    It describes where this person's own nights sit. It is not a clinical threshold.

    Args:
        values: One value per night. None is missing.
        digits: Decimals the two edges are rounded to.

    Returns:
        ``(low, high)``, or None with fewer than 14 values or when the edges meet.
    """
    present = [float(item) for item in values if item is not None]
    if len(present) < EARLY_BELOW:
        return None
    first, _, third = quantiles(present, n=_QUARTILES, method="inclusive")
    low = round(first, digits)
    high = round(third, digits)
    return (low, high) if low < high else None


def _band(values: Sequence[float | None], digits: int) -> tuple[float | None, float | None]:
    band = personal_band(values, digits)
    return (None, None) if band is None else band


def _add_overnight(
    domain: dict[str, object],
    nights: Sequence[DayRow],
    found: Sequence[NightExtras | None],
) -> None:
    first = max(0, len(nights) - OVERNIGHT_NIGHTS)
    starts: list[str | None] = []
    heart: list[list[int | None] | None] = []
    variability: list[list[int | None] | None] = []
    for position, item in enumerate(found):
        rate = None if item is None or position < first else item.heart_rate
        beat = None if item is None or position < first else item.hrv
        if rate is not None and beat is not None and beat.start != rate.start:
            beat = None
        anchor = rate if rate is not None else beat
        starts.append(None if anchor is None else anchor.start.isoformat(timespec="minutes"))
        heart.append(None if rate is None else _samples(rate, *HR_RANGE))
        variability.append(None if beat is None else _samples(beat, *HRV_RANGE))
    if any(item is not None for item in heart) or any(item is not None for item in variability):
        domain["overnight_start"] = starts
        domain["overnight_step_s"] = OVERNIGHT_STEP_S
        domain["overnight_hr_bpm"] = heart
        domain["overnight_hrv_ms"] = variability


def _samples(series: Overnight, low: float, high: float) -> list[int | None]:
    return [
        round(item) if item is not None and low <= item <= high else None for item in series.items
    ]


def _lowest_at(series: Overnight | None, lowest: float | None) -> str | None:
    if series is None or lowest is None:
        return None
    usable = [
        (item, index)
        for index, item in enumerate(series.items)
        if item is not None and HR_RANGE[0] <= item <= HR_RANGE[1]
    ]
    if not usable:
        return None
    _, index = min(usable)
    moment = series.start.timestamp() + index * OVERNIGHT_STEP_S
    return datetime.fromtimestamp(moment, tz=series.start.tzinfo).isoformat(timespec="minutes")


def _caption(count: int) -> str:
    text = f"n {count} nights in this window."
    return f"{text} Early signal." if count < EARLY_BELOW else text


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(float(value), digits)


def _night_extras(
    connection: duckdb.DuckDBPyConnection,
    rows: Sequence[DayRow],
    timezone: ZoneInfo,
) -> dict[date, NightExtras]:
    columns = optional_columns(connection, "sleep", _SLEEP_VITAL_COLUMNS)
    if not columns:
        return {}
    by_id = {row.sleep_id: row.day for row in rows if row.sleep_id is not None}
    quoted = ", ".join(f'"{name}"' for name in columns)
    found: dict[date, NightExtras] = {}
    ids = list(by_id)
    for start in range(0, len(ids), _CHUNK):
        chunk = ids[start : start + _CHUNK]
        marks = ", ".join("?" for _ in chunk)
        cursor = connection.execute(
            f'SELECT "id", {quoted} FROM "sleep" WHERE "id" IN ({marks})', chunk
        )
        for record in cursor.fetchall():
            values = dict(zip(columns, record[1:], strict=True))
            found[by_id[record[0]]] = NightExtras(
                breath=_number(values.get("average_breath")),
                heart_rate=_overnight(values.get("heart_rate"), timezone),
                hrv=_overnight(values.get("hrv"), timezone),
            )
    return found


def _trend_by_day(connection: duckdb.DuckDBPyConnection, days: set[date]) -> dict[date, float]:
    needed = ("day", "temperature_trend_deviation")
    if len(optional_columns(connection, "daily_readiness", needed)) != len(needed):
        return {}
    cursor = connection.execute(
        'SELECT "day", "temperature_trend_deviation" FROM "daily_readiness" ORDER BY "day", "id"'
    )
    last: dict[date, float | None] = {}
    for day, raw in cursor.fetchall():
        key = day.date() if isinstance(day, datetime) else day
        if key in days:
            last[key] = _number(raw)
    return {key: value for key, value in last.items() if value is not None}


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _overnight(raw: object, timezone: ZoneInfo) -> Overnight | None:
    loaded: object = raw
    if isinstance(raw, str):
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError:
            return None
    if not isinstance(loaded, dict):
        return None
    interval = _number(loaded.get("interval"))
    items = loaded.get("items")
    stamp = loaded.get("timestamp")
    if interval != OVERNIGHT_STEP_S or not isinstance(stamp, str) or not isinstance(items, list):
        return None
    if not items or len(items) > OVERNIGHT_MAX_STEPS:
        return None
    try:
        text = stamp[:-1] + "+00:00" if stamp.endswith("Z") else stamp
        start = datetime.fromisoformat(text)
    except ValueError:
        return None
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone)
    return Overnight(start.astimezone(timezone), tuple(_number(item) for item in items))
