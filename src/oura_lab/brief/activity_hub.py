"""Raw activity and daily stress facts for the personal hub snapshot (ADR 0021).

The hub reads the ``daily_activity`` rows of the latest 90 calendar days and, when the warehouse
has them, the daily stress summary, the resilience level, and the rest mode periods. It carries
facts, not scores. A missing value stays missing and is never replaced by zero. Stress is a daily
summary only: the minutes the stress frame already computes and the label Oura gives the day. There
is no intraday stress series. Every part other than the activity itself is optional and is left out
when the warehouse holds nothing for it.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import duckdb

from oura_lab.brief.frame import DayRow
from oura_lab.brief.sleep import stress_balance
from oura_lab.storage import optional_columns
from oura_lab.validate import EARLY_BELOW

ACTIVITY_DOMAIN_ID = "activity"
HUB_DAYS = 90
CLASS_DAYS = 14
CLASS_STEP_MIN = 5
CLASS_START_MIN = 240
CLASS_MAX_STEPS = 288
MAX_REST_PERIODS = 20
STRESS_SUMMARIES = frozenset({"restored", "normal", "stressful"})
RESILIENCE_LEVELS = frozenset({"limited", "adequate", "solid", "strong", "exceptional"})
CLASS_PATTERN = re.compile(r"^[0-5]+$")
_ACTIVITY_COLUMNS = (
    "day",
    "steps",
    "active_calories",
    "total_calories",
    "equivalent_walking_distance",
    "low_activity_time",
    "medium_activity_time",
    "high_activity_time",
    "sedentary_time",
    "non_wear_time",
    "class_5_min",
)
_MAX_STEPS = 200_000
_MAX_KCAL = 20_000
_MAX_DISTANCE_M = 300_000
_MINUTES_PER_DAY = 1440.0


@dataclass(frozen=True, slots=True)
class DayActivity:
    """The activity facts of one day. A value Oura did not report is None."""

    steps: int
    active_kcal: int | None
    total_kcal: int | None
    distance_m: int | None
    low_min: float | None
    medium_min: float | None
    high_min: float | None
    sedentary_min: float | None
    non_wear_min: float | None
    classes: str | None


@dataclass(frozen=True, slots=True)
class RestPeriod:
    """One rest mode period. ``end`` is None while the period is open."""

    start: date
    end: date | None


@dataclass(frozen=True, slots=True)
class ActivityExtras:
    """Activity days, resilience levels, and rest mode periods read from the warehouse."""

    days: Mapping[date, DayActivity]
    resilience: Mapping[date, str]
    rest: tuple[RestPeriod, ...]


def load_activity_extras(connection: duckdb.DuckDBPyConnection, today: date) -> ActivityExtras:
    """Read the activity of the latest 90 calendar days and the optional extras.

    A missing table or column leaves that part empty. A day whose stored step count is 0 is
    treated as having no reading, the same rule the brief frame applies, so a day without the ring
    does not become a zero activity day.

    Args:
        connection: An open DuckDB connection. This function only reads.
        today: The local date. No day after it is read.

    Returns:
        The facts of every day in the window that has a step count, the resilience level of each
        day that has a known level, and the rest mode periods that touch the window.
    """
    first = today - timedelta(days=HUB_DAYS - 1)
    return ActivityExtras(
        days=_activity_days(connection, first, today),
        resilience=_resilience(connection, first, today),
        rest=_rest_periods(connection, first, today),
    )


def activity_domain(
    extras: ActivityExtras,
    rows: Sequence[DayRow],
    today: date,
) -> dict[str, object] | None:
    """Build the ``domains.activity`` object for the latest 90 calendar days.

    The days run without a gap from the first to the last day that has a step count, so a missing
    day is a null entry and not a missing position.

    Args:
        extras: What ``load_activity_extras`` read.
        rows: Every frame day. The stress minutes and the stress summary come from them, on the
            days the brief frame already counts as usable.
        today: The local date. When the last day is today, ``partial_day`` names it.

    Returns:
        The domain object, or None when no day has a step count.
    """
    present = sorted(day for day in extras.days if day <= today)
    if not present:
        return None
    last = present[-1]
    first = max(present[0], last - timedelta(days=HUB_DAYS - 1))
    window = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    found = [extras.days.get(day) for day in window]
    count = sum(1 for item in found if item is not None)
    domain: dict[str, object] = {
        "id": ACTIVITY_DOMAIN_ID,
        "n": count,
        "early": count < EARLY_BELOW,
        "days": [day.isoformat() for day in window],
        "title": "Activity",
        "caption": _caption(count),
        "step_count": [None if item is None else item.steps for item in found],
        "active_kcal": [None if item is None else item.active_kcal for item in found],
        "total_kcal": [None if item is None else item.total_kcal for item in found],
        "walking_equivalent_m": [None if item is None else item.distance_m for item in found],
        "low_min": [None if item is None else item.low_min for item in found],
        "medium_min": [None if item is None else item.medium_min for item in found],
        "high_min": [None if item is None else item.high_min for item in found],
        "sedentary_min": [None if item is None else item.sedentary_min for item in found],
        "non_wear_min": [None if item is None else item.non_wear_min for item in found],
    }
    if last == today:
        domain["partial_day"] = today.isoformat()
    _add_stress(domain, rows, window)
    resilience = [extras.resilience.get(day) for day in window]
    if any(item is not None for item in resilience):
        domain["resilience_level"] = resilience
    periods = _periods_in(extras.rest, first, last)
    if periods:
        domain["rest_mode_periods"] = periods
    _add_classes(domain, found)
    return domain


def _caption(count: int) -> str:
    text = f"n {count} days in this window."
    return f"{text} Early signal." if count < EARLY_BELOW else text


def _add_stress(domain: dict[str, object], rows: Sequence[DayRow], window: Sequence[date]) -> None:
    balance = stress_balance(rows)
    minutes = {
        day: (stress, recovery)
        for day, stress, recovery in zip(
            balance.days, balance.stress_min, balance.recovery_min, strict=True
        )
    }
    summaries = {row.day: row.stress_summary for row in rows}
    stress = [_rounded(minutes[day][0]) if day in minutes else None for day in window]
    if not any(item is not None for item in stress):
        return
    recovery = [_rounded(minutes[day][1]) if day in minutes else None for day in window]
    labels = [_summary(summaries.get(day)) if day in minutes else None for day in window]
    domain["stress_min"] = stress
    domain["recovery_min"] = recovery
    if any(item is not None for item in labels):
        domain["stress_summary"] = labels


def _add_classes(domain: dict[str, object], found: Sequence[DayActivity | None]) -> None:
    first = max(0, len(found) - CLASS_DAYS)
    series: list[str | None] = [
        _classes(None if item is None else item.classes) if position >= first else None
        for position, item in enumerate(found)
    ]
    if any(item is not None for item in series):
        domain["class_5_min"] = series
        domain["class_step_min"] = CLASS_STEP_MIN
        domain["class_start_min"] = CLASS_START_MIN


def _classes(value: str | None) -> str | None:
    if value is None or len(value) > CLASS_MAX_STEPS or CLASS_PATTERN.fullmatch(value) is None:
        return None
    return value


def _summary(value: str | None) -> str | None:
    return value if value in STRESS_SUMMARIES else None


def _periods_in(
    periods: Sequence[RestPeriod], first: date, last: date
) -> list[dict[str, str | None]]:
    kept = [
        item for item in periods if item.start <= last and (item.end is None or item.end >= first)
    ]
    kept.sort(key=lambda item: item.start)
    return [
        {"start": item.start.isoformat(), "end": None if item.end is None else item.end.isoformat()}
        for item in kept[-MAX_REST_PERIODS:]
    ]


def _rounded(value: float | None) -> float | None:
    return None if value is None else round(float(value), 1)


def _activity_days(
    connection: duckdb.DuckDBPyConnection, first: date, last: date
) -> dict[date, DayActivity]:
    present = optional_columns(connection, "daily_activity", ("id", *_ACTIVITY_COLUMNS))
    columns = tuple(name for name in present if name != "id")
    if "day" not in columns or "steps" not in columns:
        return {}
    quoted = ", ".join(f'"{name}"' for name in columns)
    order = ' ORDER BY "day", "id"' if "id" in present else ' ORDER BY "day"'
    cursor = connection.execute(
        f'SELECT {quoted} FROM "daily_activity" WHERE "day" >= ? AND "day" <= ?{order}',
        [first, last],
    )
    found: dict[date, DayActivity] = {}
    for record in cursor.fetchall():
        values = dict(zip(columns, record, strict=True))
        day = _as_day(values["day"])
        steps = _whole(values.get("steps"), _MAX_STEPS)
        if day is None:
            continue
        if steps is None or steps == 0:
            found.pop(day, None)
            continue
        found[day] = DayActivity(
            steps=steps,
            active_kcal=_whole(values.get("active_calories"), _MAX_KCAL),
            total_kcal=_whole(values.get("total_calories"), _MAX_KCAL),
            distance_m=_whole(values.get("equivalent_walking_distance"), _MAX_DISTANCE_M),
            low_min=_minutes(values.get("low_activity_time")),
            medium_min=_minutes(values.get("medium_activity_time")),
            high_min=_minutes(values.get("high_activity_time")),
            sedentary_min=_minutes(values.get("sedentary_time")),
            non_wear_min=_minutes(values.get("non_wear_time")),
            classes=_text(values.get("class_5_min")),
        )
    return found


def _resilience(connection: duckdb.DuckDBPyConnection, first: date, last: date) -> dict[date, str]:
    if len(optional_columns(connection, "daily_resilience", ("day", "level"))) != 2:
        return {}
    cursor = connection.execute(
        'SELECT "day", "level" FROM "daily_resilience" WHERE "day" >= ? AND "day" <= ?'
        ' ORDER BY "day", "id"',
        [first, last],
    )
    found: dict[date, str] = {}
    for raw_day, raw_level in cursor.fetchall():
        day = _as_day(raw_day)
        level = raw_level.strip().lower() if isinstance(raw_level, str) else None
        if day is None:
            continue
        if level in RESILIENCE_LEVELS:
            found[day] = level
        else:
            found.pop(day, None)
    return found


def _rest_periods(
    connection: duckdb.DuckDBPyConnection, first: date, last: date
) -> tuple[RestPeriod, ...]:
    if len(optional_columns(connection, "rest_mode_period", ("start_day", "end_day"))) != 2:
        return ()
    cursor = connection.execute(
        'SELECT "start_day", "end_day" FROM "rest_mode_period" ORDER BY "start_day", "id"'
    )
    found: list[RestPeriod] = []
    for raw_start, raw_end in cursor.fetchall():
        start = _as_day(raw_start)
        end = _as_day(raw_end)
        if start is None or (end is not None and end < start):
            continue
        if start <= last and (end is None or end >= first):
            found.append(RestPeriod(start, end))
    return tuple(found)


def _as_day(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) and number >= 0.0 else None


def _whole(value: object, limit: int) -> int | None:
    number = _number(value)
    if number is None or number > limit:
        return None
    return round(number)


def _minutes(value: object) -> float | None:
    seconds = _number(value)
    if seconds is None:
        return None
    minutes = seconds / 60.0
    return round(minutes, 1) if minutes <= _MINUTES_PER_DAY else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None
