"""Daily heart rate, workouts and sessions for the personal hub snapshot (ADR 0022).

The hub reads awake heart rate samples, workouts and sessions of the latest 90 calendar days.
Daily range uses samples whose source is awake, bucketed on the calendar day of the given zone.
A missing value stays missing and is never replaced by zero. Workouts and sessions of the latest
28 days are optional lists. The 5 minute curve of the latest 14 days is optional, and an
unrecorded interval stays null.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.storage import optional_columns
from oura_lab.validate import EARLY_BELOW

HEART_DOMAIN_ID = "heart"
HEART_ZONE = ZoneInfo("America/Mexico_City")
HUB_DAYS = 90
EVENT_DAYS = 28
CURVE_DAYS = 14
CURVE_STEP_S = 300
CURVE_MAX_STEPS = 288
MAX_EVENTS = 80
HR_RANGE = (20, 250)
INTENSITIES = frozenset({"easy", "moderate", "hard"})
_AWAKE = "awake"
_CURVE_SOURCES = frozenset({"awake", "workout", "session"})


@dataclass(frozen=True, slots=True)
class HeartSample:
    """One heart rate sample in the hub zone."""

    moment: datetime
    bpm: int
    source: str


@dataclass(frozen=True, slots=True)
class WorkoutEvent:
    """One workout. Intensity and calories stay None when Oura did not report them."""

    day: date
    activity: str
    duration_min: float
    intensity: str | None
    kcal: float | None
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class SessionEvent:
    """One guided or unguided session."""

    day: date
    session_type: str
    duration_min: float
    start: datetime
    end: datetime


@dataclass(frozen=True, slots=True)
class HeartExtras:
    """Heart rate samples, workouts and sessions read from the warehouse."""

    samples: tuple[HeartSample, ...]
    workouts: tuple[WorkoutEvent, ...]
    sessions: tuple[SessionEvent, ...]


def load_heart_extras(
    connection: duckdb.DuckDBPyConnection, today: date, timezone: ZoneInfo
) -> HeartExtras:
    """Read heart rate, workouts and sessions of the latest 90 calendar days.

    A missing table or column leaves that part empty. Samples outside the allowed
    heart rate range are dropped and are not repaired.

    Args:
        connection: An open DuckDB connection. This function only reads.
        today: The local date. No day after it is read.
        timezone: Zone used to bucket a timestamp onto a calendar day.

    Returns:
        The samples, workouts and sessions that fall in the window.
    """
    first = today - timedelta(days=HUB_DAYS - 1)
    return HeartExtras(
        samples=_samples(connection, first, today, timezone),
        workouts=_workouts(connection, first, today, timezone),
        sessions=_sessions(connection, first, today, timezone),
    )


def heart_domain(extras: HeartExtras, today: date, timezone: ZoneInfo) -> dict[str, object] | None:
    """Build the ``domains.heart`` object for the latest 90 calendar days.

    The days run without a gap from the first to the last day that has an awake
    reading, a workout or a session.

    Args:
        extras: What ``load_heart_extras`` read.
        today: The local date. No day after it is carried.
        timezone: Zone used to bucket samples. Kept for the curve alignment.

    Returns:
        The domain object, or None when no day has a reading or an event.
    """
    awake_by_day = _awake_by_day(extras.samples)
    event_days = {item.day for item in extras.workouts} | {item.day for item in extras.sessions}
    present = sorted(day for day in set(awake_by_day) | event_days if day <= today)
    if not present:
        return None
    last = present[-1]
    first = max(present[0], last - timedelta(days=HUB_DAYS - 1))
    window = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    ranges = [_range(awake_by_day.get(day, ())) for day in window]
    count = sum(1 for day in window if day in awake_by_day or day in event_days)
    domain: dict[str, object] = {
        "id": HEART_DOMAIN_ID,
        "n": count,
        "early": count < EARLY_BELOW,
        "days": [day.isoformat() for day in window],
        "title": "Heart rate",
        "caption": _caption(count),
        "hr_min_bpm": [item[0] for item in ranges],
        "hr_max_bpm": [item[1] for item in ranges],
        "hr_avg_awake_bpm": [item[2] for item in ranges],
    }
    workouts = _workout_payload(extras.workouts, last)
    if workouts:
        domain["workouts"] = workouts
    sessions = _session_payload(extras.sessions, last)
    if sessions:
        domain["sessions"] = sessions
    _add_curve(domain, extras.samples, window, timezone)
    return domain


def _caption(count: int) -> str:
    text = f"n {count} days in this window."
    return f"{text} Early signal." if count < EARLY_BELOW else text


def _awake_by_day(samples: Sequence[HeartSample]) -> dict[date, tuple[int, ...]]:
    grouped: dict[date, list[int]] = {}
    for sample in samples:
        if sample.source != _AWAKE:
            continue
        grouped.setdefault(sample.moment.date(), []).append(sample.bpm)
    return {day: tuple(values) for day, values in grouped.items()}


def _range(values: Sequence[int]) -> tuple[int | None, int | None, int | None]:
    if not values:
        return None, None, None
    mean = round(sum(values) / len(values))
    return min(values), max(values), mean


def _workout_payload(workouts: Sequence[WorkoutEvent], last: date) -> list[dict[str, object]]:
    first = last - timedelta(days=EVENT_DAYS - 1)
    kept = [item for item in workouts if first <= item.day <= last]
    kept.sort(key=lambda item: (item.day, item.start))
    return [
        {
            "day": item.day.isoformat(),
            "activity": item.activity,
            "duration_min": item.duration_min,
            "intensity": item.intensity,
            "kcal": item.kcal,
            "start": item.start.isoformat(),
            "end": item.end.isoformat(),
        }
        for item in kept[-MAX_EVENTS:]
    ]


def _session_payload(sessions: Sequence[SessionEvent], last: date) -> list[dict[str, object]]:
    first = last - timedelta(days=EVENT_DAYS - 1)
    kept = [item for item in sessions if first <= item.day <= last]
    kept.sort(key=lambda item: (item.day, item.start))
    return [
        {
            "day": item.day.isoformat(),
            "session_type": item.session_type,
            "duration_min": item.duration_min,
            "start": item.start.isoformat(),
        }
        for item in kept[-MAX_EVENTS:]
    ]


def _add_curve(
    domain: dict[str, object],
    samples: Sequence[HeartSample],
    window: Sequence[date],
    timezone: ZoneInfo,
) -> None:
    first = max(0, len(window) - CURVE_DAYS)
    series: list[list[int | None] | None] = []
    any_curve = False
    for position, day in enumerate(window):
        if position < first:
            series.append(None)
            continue
        curve = _day_curve(samples, day, timezone)
        series.append(curve)
        if curve is not None:
            any_curve = True
    if any_curve:
        domain["hr_5_min"] = series
        domain["hr_step_s"] = CURVE_STEP_S


def _day_curve(
    samples: Sequence[HeartSample], day: date, timezone: ZoneInfo
) -> list[int | None] | None:
    buckets: list[list[int]] = [[] for _ in range(CURVE_MAX_STEPS)]
    found = False
    for sample in samples:
        if sample.source not in _CURVE_SOURCES:
            continue
        local = sample.moment.astimezone(timezone)
        if local.date() != day:
            continue
        minute = local.hour * 60 + local.minute
        index = minute // 5
        if 0 <= index < CURVE_MAX_STEPS:
            buckets[index].append(sample.bpm)
            found = True
    if not found:
        return None
    return [None if not bucket else round(sum(bucket) / len(bucket)) for bucket in buckets]


def _samples(
    connection: duckdb.DuckDBPyConnection, first: date, last: date, timezone: ZoneInfo
) -> tuple[HeartSample, ...]:
    if len(optional_columns(connection, "heartrate", ("timestamp", "bpm", "source"))) != 3:
        return ()
    cursor = connection.execute(
        'SELECT "timestamp", "bpm", "source" FROM "heartrate" ORDER BY "timestamp"'
    )
    found: list[HeartSample] = []
    for raw_stamp, raw_bpm, raw_source in cursor.fetchall():
        moment = _as_moment(raw_stamp, timezone)
        bpm = _bpm(raw_bpm)
        source = raw_source.strip().lower() if isinstance(raw_source, str) else ""
        if moment is None or bpm is None:
            continue
        day = moment.date()
        if first <= day <= last:
            found.append(HeartSample(moment, bpm, source or "unknown"))
    return tuple(found)


def _workouts(
    connection: duckdb.DuckDBPyConnection, first: date, last: date, timezone: ZoneInfo
) -> tuple[WorkoutEvent, ...]:
    needed = ("day", "activity", "start_datetime", "end_datetime", "intensity", "calories")
    present = optional_columns(connection, "workout", needed)
    if "day" not in present or "start_datetime" not in present or "end_datetime" not in present:
        return ()
    quoted = ", ".join(f'"{name}"' for name in present)
    cursor = connection.execute(
        f'SELECT {quoted} FROM "workout" WHERE "day" >= ? AND "day" <= ? ORDER BY "day"',
        [first, last],
    )
    found: list[WorkoutEvent] = []
    for record in cursor.fetchall():
        values = dict(zip(present, record, strict=True))
        day = _as_day(values.get("day"))
        start = _as_moment(values.get("start_datetime"), timezone)
        end = _as_moment(values.get("end_datetime"), timezone)
        activity = _label(values.get("activity"))
        if day is None or start is None or end is None or activity is None or end < start:
            continue
        duration = round((end - start).total_seconds() / 60.0, 1)
        if duration > 1440:
            continue
        found.append(
            WorkoutEvent(
                day=day,
                activity=activity,
                duration_min=duration,
                intensity=_intensity(values.get("intensity")),
                kcal=_kcal(values.get("calories")),
                start=start,
                end=end,
            )
        )
    return tuple(found)


def _sessions(
    connection: duckdb.DuckDBPyConnection, first: date, last: date, timezone: ZoneInfo
) -> tuple[SessionEvent, ...]:
    needed = ("day", "type", "start_datetime", "end_datetime")
    present = optional_columns(connection, "session", needed)
    if len(present) != 4:
        return ()
    cursor = connection.execute(
        'SELECT "day", "type", "start_datetime", "end_datetime" FROM "session"'
        ' WHERE "day" >= ? AND "day" <= ? ORDER BY "day"',
        [first, last],
    )
    found: list[SessionEvent] = []
    for raw_day, raw_type, raw_start, raw_end in cursor.fetchall():
        day = _as_day(raw_day)
        start = _as_moment(raw_start, timezone)
        end = _as_moment(raw_end, timezone)
        kind = _label(raw_type)
        if day is None or start is None or end is None or kind is None or end < start:
            continue
        duration = round((end - start).total_seconds() / 60.0, 1)
        if duration > 1440:
            continue
        found.append(SessionEvent(day, kind, duration, start, end))
    return tuple(found)


def _as_day(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None
    return None


def _as_moment(value: object, timezone: ZoneInfo) -> datetime | None:
    if isinstance(value, datetime):
        parsed = value if value.tzinfo is not None else value.replace(tzinfo=timezone)
        return parsed.astimezone(timezone)
    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    return parsed.astimezone(timezone)


def _bpm(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    whole = round(number)
    low, high = HR_RANGE
    return whole if low <= whole <= high else None


def _kcal(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    if not math.isfinite(number) or number < 0 or number > 20000:
        return None
    return round(number, 1)


def _intensity(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip().lower()
    return text if text in INTENSITIES else None


def _label(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > 64:
        return None
    return text
