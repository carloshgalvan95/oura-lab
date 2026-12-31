"""Daily frame built from the local warehouse.

The connection is read-only. A missing measurement stays missing. Night and
nap rules follow the brief engine specification.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.brief.config import AnalyticsConfig, load_json_value
from oura_lab.config import ConfigError
from oura_lab.storage import optional_columns, require_columns

_SLEEP_COLUMNS = (
    "id",
    "day",
    "type",
    "bedtime_start",
    "bedtime_end",
    "total_sleep_duration",
    "latency",
    "average_hrv",
    "lowest_heart_rate",
    "deep_sleep_duration",
    "rem_sleep_duration",
    "light_sleep_duration",
    "awake_time",
)
_SLEEP_OPTIONAL_COLUMNS = ("efficiency", "sleep_phase_5_min")
_READINESS_COLUMNS = ("id", "day", "score", "temperature_deviation")
_ACTIVITY_COLUMNS = (
    "id",
    "day",
    "steps",
    "medium_activity_time",
    "high_activity_time",
    "sedentary_time",
)
_STRESS_COLUMNS = ("id", "day", "stress_high", "recovery_high", "day_summary")
_RING_COLUMNS = ("set_up_at",)

_MIN_NIGHT_HOURS = 3.0
_MIN_NAP_HOURS = 0.1
_NAP_HOUR_START = 8
_NAP_HOUR_END = 20


class BriefError(Exception):
    """Raised when the warehouse cannot be turned into a brief frame."""


@dataclass(frozen=True, slots=True)
class Nap:
    """One nap on the local calendar date of its start.

    ``start_h`` is the local hour plus the minute fraction. ``hours`` is the
    duration in hours.
    """

    start_h: float
    hours: float


@dataclass(frozen=True, slots=True)
class DayRow:
    """One day in the frame.

    Missing measurements are None. ``nap_h`` is 0 when the day has no nap.
    ``total_h`` is None when the day has no night. ``steps`` of 0 leaves
    ``active_min`` and ``sed_min`` missing, matching the activity quirk.
    """

    day: date
    night_h: float | None
    bedtime_start: datetime | None
    bedtime_end: datetime | None
    lat_min: float | None
    hrv: float | None
    rhr_min: float | None
    deep_h: float | None
    rem_h: float | None
    light_h: float | None
    awake_h: float | None
    naps: tuple[Nap, ...]
    nap_h: float
    total_h: float | None
    target_h: float
    readiness: float | None
    temp: float | None
    steps: int | None
    active_min: float | None
    sed_min: float | None
    stress_high_min: float | None
    recovery_high_min: float | None
    stress_bal: float | None
    stress_ok: bool
    bed_min: float | None
    wake_min: float | None
    valid: bool
    complete: bool
    corrected: bool
    efficiency_pct: float | None = None
    phase_5_min: str | None = None
    sleep_id: str | None = None
    stress_summary: str | None = None


@dataclass(frozen=True, slots=True)
class Frame:
    """Every indexed day, plus the valid nights in oldest-to-newest order.

    ``setup_date`` is the earliest parsed ring setup date, or None when no
    setup time is stored.
    """

    rows: tuple[DayRow, ...]
    valid_rows: tuple[DayRow, ...]
    setup_date: date | None


def open_warehouse(path: Path) -> duckdb.DuckDBPyConnection:
    """Open the DuckDB warehouse read-only.

    Args:
        path: Path to ``oura.duckdb``.

    Returns:
        An open read-only connection.

    Raises:
        BriefError: When the file is missing or cannot be opened.
    """
    if not path.is_file():
        raise BriefError("warehouse database is missing")
    try:
        return duckdb.connect(str(path), read_only=True)
    except duckdb.Error:
        raise BriefError("warehouse database cannot be opened") from None


def load_frame(
    connection: duckdb.DuckDBPyConnection,
    analytics: AnalyticsConfig,
    *,
    timezone: ZoneInfo,
    today: date,
) -> Frame:
    """Read the warehouse tables and build the daily frame.

    Args:
        connection: An open DuckDB connection. This function only reads.
        analytics: Targets and the optional correction-notes path.
        timezone: Zone used to interpret naive timestamps and nap hours.
        today: The local date. A day on this date is not complete.

    Returns:
        The frame. It may contain fewer than five valid nights. The brief
        command rejects that sample later.

    Raises:
        SchemaError: When a required table or column is missing.
        BriefError: When a stored value has an unexpected type.
        ConfigError: When the correction file is set but unusable.
    """
    require_columns(connection, "sleep", _SLEEP_COLUMNS)
    sleep_columns = _SLEEP_COLUMNS + optional_columns(connection, "sleep", _SLEEP_OPTIONAL_COLUMNS)
    require_columns(connection, "daily_readiness", _READINESS_COLUMNS)
    require_columns(connection, "daily_activity", _ACTIVITY_COLUMNS)
    require_columns(connection, "daily_stress", _STRESS_COLUMNS)
    require_columns(connection, "ring_configuration", _RING_COLUMNS)
    return build_frame(
        sleep=_fetch(connection, "sleep", sleep_columns),
        readiness=_fetch(connection, "daily_readiness", _READINESS_COLUMNS),
        activity=_fetch(connection, "daily_activity", _ACTIVITY_COLUMNS),
        stress=_fetch(connection, "daily_stress", _STRESS_COLUMNS),
        setup_values=_setup_values(connection),
        analytics=analytics,
        timezone=timezone,
        today=today,
    )


def build_frame(
    *,
    sleep: Sequence[Mapping[str, object]],
    readiness: Sequence[Mapping[str, object]],
    activity: Sequence[Mapping[str, object]],
    stress: Sequence[Mapping[str, object]],
    setup_values: Sequence[object],
    analytics: AnalyticsConfig,
    timezone: ZoneInfo,
    today: date,
) -> Frame:
    """Build a frame from already loaded rows.

    Args:
        sleep: Sleep rows. Column names match the warehouse.
        readiness: Daily readiness rows.
        activity: Daily activity rows.
        stress: Daily stress rows.
        setup_values: ``ring_configuration.set_up_at`` values.
        analytics: Targets and the optional correction-notes path.
        timezone: Zone for timestamps.
        today: The local date. That date is not complete.

    Returns:
        The frame, oldest day first.

    Raises:
        BriefError: When a stored value has an unexpected type.
        ConfigError: When the correction file is set but unusable.
    """
    nights = _nights(sleep, timezone)
    readiness_by_day = _by_day(readiness, "daily_readiness")
    activity_by_day = _by_day(activity, "daily_activity")
    stress_by_day = _by_day(stress, "daily_stress")
    index = sorted(set(nights) | set(readiness_by_day) | set(activity_by_day))
    corrections = _corrections(analytics.correction_notes_path)
    setup = _earliest_setup(setup_values, timezone)
    naps = _naps(sleep, timezone, set(index))
    rows: list[DayRow] = []
    for day in index:
        rows.append(
            _finalize(
                day,
                nights.get(day),
                readiness_by_day.get(day),
                activity_by_day.get(day),
                stress_by_day.get(day),
                naps.get(day, ()),
                corrections.get(day),
                analytics,
                setup,
                today,
            )
        )
    valid = tuple(row for row in rows if row.valid)
    return Frame(rows=tuple(rows), valid_rows=valid, setup_date=setup)


def _fetch(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    columns: Sequence[str],
) -> list[dict[str, object]]:
    quoted = ", ".join(f'"{name}"' for name in columns)
    order = ' ORDER BY "day", "id"' if "day" in columns and "id" in columns else ""
    cursor = connection.execute(f'SELECT {quoted} FROM "{table}"{order}')
    found: list[dict[str, object]] = []
    for raw in cursor.fetchall():
        found.append({columns[index]: raw[index] for index in range(len(columns))})
    return found


def _setup_values(connection: duckdb.DuckDBPyConnection) -> list[object]:
    cursor = connection.execute('SELECT "set_up_at" FROM "ring_configuration" ORDER BY "id"')
    return [row[0] for row in cursor.fetchall()]


@dataclass(slots=True)
class _Night:
    seconds: float | None
    bedtime_start: datetime | None
    bedtime_end: datetime | None
    lat_min: float | None
    hrv: float | None
    rhr_min: float | None
    deep_h: float | None
    rem_h: float | None
    light_h: float | None
    awake_h: float | None
    efficiency: float | None
    phase_5_min: str | None
    sleep_id: str | None


def _nights(
    rows: Sequence[Mapping[str, object]],
    timezone: ZoneInfo,
) -> dict[date, _Night]:
    best: dict[date, _Night] = {}
    for row in rows:
        if row.get("type") != "long_sleep":
            continue
        day = _as_date(row.get("day"), "sleep")
        seconds = _optional_float(row.get("total_sleep_duration"), "total_sleep_duration")
        current = best.get(day)
        if current is not None and not _longer(seconds, current.seconds):
            continue
        best[day] = _Night(
            seconds=seconds,
            bedtime_start=_timestamp(row.get("bedtime_start"), timezone, "bedtime_start"),
            bedtime_end=_timestamp(row.get("bedtime_end"), timezone, "bedtime_end"),
            lat_min=_minutes(row.get("latency"), "latency"),
            hrv=_optional_float(row.get("average_hrv"), "average_hrv"),
            rhr_min=_optional_float(row.get("lowest_heart_rate"), "lowest_heart_rate"),
            deep_h=_hours(row.get("deep_sleep_duration"), "deep_sleep_duration"),
            rem_h=_hours(row.get("rem_sleep_duration"), "rem_sleep_duration"),
            light_h=_hours(row.get("light_sleep_duration"), "light_sleep_duration"),
            awake_h=_hours(row.get("awake_time"), "awake_time"),
            efficiency=_optional_float(row.get("efficiency"), "efficiency"),
            phase_5_min=_phase_string(row.get("sleep_phase_5_min")),
            sleep_id=_record_id(row.get("id")),
        )
    return best


def _longer(new: float | None, old: float | None) -> bool:
    if new is None:
        return False
    if old is None:
        return True
    return new > old


def _naps(
    rows: Sequence[Mapping[str, object]],
    timezone: ZoneInfo,
    index: set[date],
) -> dict[date, tuple[Nap, ...]]:
    grouped: dict[date, list[Nap]] = {}
    for row in rows:
        kind = row.get("type")
        if kind not in {"sleep", "late_nap"}:
            continue
        start = _timestamp(row.get("bedtime_start"), timezone, "bedtime_start")
        if start is None:
            continue
        if start.hour < _NAP_HOUR_START or start.hour >= _NAP_HOUR_END:
            continue
        seconds = _optional_float(row.get("total_sleep_duration"), "total_sleep_duration")
        if seconds is None:
            continue
        hours = seconds / 3600.0
        if hours < _MIN_NAP_HOURS:
            continue
        nap_day = start.date()
        if nap_day not in index:
            continue
        start_h = start.hour + start.minute / 60.0 + start.second / 3600.0
        grouped.setdefault(nap_day, []).append(Nap(start_h=start_h, hours=hours))
    return {day: tuple(items) for day, items in grouped.items()}


def _by_day(
    rows: Sequence[Mapping[str, object]],
    table: str,
) -> dict[date, Mapping[str, object]]:
    found: dict[date, Mapping[str, object]] = {}
    for row in rows:
        found[_as_date(row.get("day"), table)] = row
    return found


def _finalize(
    day: date,
    night: _Night | None,
    readiness: Mapping[str, object] | None,
    activity: Mapping[str, object] | None,
    stress: Mapping[str, object] | None,
    naps: tuple[Nap, ...],
    correction_hours: float | None,
    analytics: AnalyticsConfig,
    setup: date | None,
    today: date,
) -> DayRow:
    night_h = None if night is None or night.seconds is None else night.seconds / 3600.0
    awake_h = None if night is None else night.awake_h
    corrected = False
    if (
        night is not None
        and night_h is not None
        and awake_h is not None
        and correction_hours is not None
        and correction_hours > 0.0
        and awake_h > 0.0
    ):
        moved = min(correction_hours, awake_h)
        night_h += moved
        awake_h -= moved
        corrected = True
    nap_h = sum(item.hours for item in naps)
    total_h = None if night is None or night_h is None else night_h + nap_h
    complete = day < today
    steps = None if activity is None else _optional_int(activity.get("steps"), "steps")
    active_min, sed_min = _activity(activity, complete=complete, steps=steps)
    stress_high, recovery, summary = _stress_fields(stress)
    stress_ok = complete and stress_high is not None and summary is not None
    balance: float | None
    if not stress_ok or stress_high is None:
        stress_high = None
        recovery = None
        balance = None
    elif recovery is None:
        balance = None
    else:
        balance = recovery - stress_high
    target = (
        analytics.weekend_sleep_target_hours
        if day.weekday() >= 5
        else analytics.weekday_sleep_target_hours
    )
    valid = (
        night is not None
        and night_h is not None
        and night_h >= _MIN_NIGHT_HOURS
        and (setup is None or day > setup)
    )
    return DayRow(
        day=day,
        night_h=night_h,
        bedtime_start=None if night is None else night.bedtime_start,
        bedtime_end=None if night is None else night.bedtime_end,
        lat_min=None if night is None else night.lat_min,
        hrv=None if night is None else night.hrv,
        rhr_min=None if night is None else night.rhr_min,
        deep_h=None if night is None else night.deep_h,
        rem_h=None if night is None else night.rem_h,
        light_h=None if night is None else night.light_h,
        awake_h=awake_h,
        naps=naps,
        nap_h=nap_h,
        total_h=total_h,
        target_h=target,
        readiness=None if readiness is None else _optional_float(readiness.get("score"), "score"),
        temp=None
        if readiness is None
        else _optional_float(readiness.get("temperature_deviation"), "temperature_deviation"),
        steps=steps,
        active_min=active_min,
        sed_min=sed_min,
        stress_high_min=stress_high,
        recovery_high_min=recovery,
        stress_bal=balance,
        stress_ok=stress_ok,
        bed_min=None if night is None else _bed_min(night.bedtime_start),
        wake_min=None if night is None else _wake_min(night.bedtime_end),
        valid=valid,
        complete=complete,
        corrected=corrected,
        efficiency_pct=None if night is None else night.efficiency,
        phase_5_min=None if night is None else night.phase_5_min,
        sleep_id=None if night is None else night.sleep_id,
        stress_summary=summary if stress_ok else None,
    )


def _activity(
    row: Mapping[str, object] | None,
    *,
    complete: bool,
    steps: int | None,
) -> tuple[float | None, float | None]:
    # A stored 0 is treated as missing, so a day with no recorded steps does
    # not become a zero-activity day.
    if row is None or not complete or steps is None or steps == 0:
        return None, None
    medium = _minutes(row.get("medium_activity_time"), "medium_activity_time")
    high = _minutes(row.get("high_activity_time"), "high_activity_time")
    sedentary = _minutes(row.get("sedentary_time"), "sedentary_time")
    active = None if medium is None or high is None else medium + high
    return active, sedentary


def _stress_fields(
    row: Mapping[str, object] | None,
) -> tuple[float | None, float | None, str | None]:
    if row is None:
        return None, None, None
    summary = row.get("day_summary")
    label: str | None
    if summary is None:
        label = None
    elif isinstance(summary, str):
        label = summary.strip() or None
    else:
        raise BriefError("column day_summary has an invalid type")
    return (
        _minutes(row.get("stress_high"), "stress_high"),
        _minutes(row.get("recovery_high"), "recovery_high"),
        label,
    )


def _corrections(path: Path | None) -> dict[date, float]:
    if path is None:
        return {}
    if not path.is_file():
        raise ConfigError("sleep correction file is missing")
    loaded = load_json_value(path, "sleep correction")
    if not isinstance(loaded, list):
        raise ConfigError("sleep correction file must be a list")
    totals: dict[date, float] = {}
    for item in loaded:
        if not isinstance(item, dict):
            raise ConfigError("sleep correction entry must be an object")
        unknown = set(item) - {"day", "hours"}
        if unknown:
            name = sorted(str(key) for key in unknown)[0]
            raise ConfigError(f"sleep correction entry has unknown key '{name}'")
        if "day" not in item or "hours" not in item:
            raise ConfigError("sleep correction entry needs day and hours")
        day = _correction_day(item.get("day"))
        hours = _correction_hours(item.get("hours"))
        totals[day] = totals.get(day, 0.0) + hours
    return totals


def _correction_day(value: object) -> date:
    if not isinstance(value, str):
        raise ConfigError("sleep correction day must be a date string")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ConfigError("sleep correction day must be a date string") from None


def _correction_hours(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError("sleep correction hours must be a number")
    hours = float(value)
    if not math.isfinite(hours) or hours < 0.0:
        raise ConfigError("sleep correction hours must be zero or greater")
    return hours


def _earliest_setup(values: Sequence[object], timezone: ZoneInfo) -> date | None:
    found: date | None = None
    for value in values:
        parsed = _timestamp(value, timezone, "set_up_at")
        if parsed is None:
            continue
        current = parsed.date()
        if found is None or current < found:
            found = current
    return found


def _as_date(value: object, table: str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise BriefError(f"{table} day is not a valid date") from None
    raise BriefError(f"{table} day is missing")


def _timestamp(value: object, timezone: ZoneInfo, column: str) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        text = value.strip()
        if text == "":
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            raise BriefError(f"column {column} is not a valid timestamp") from None
    else:
        raise BriefError(f"column {column} is not a valid timestamp")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    return parsed.astimezone(timezone)


def _optional_float(value: object, column: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise BriefError(f"column {column} has an invalid type")
    number = float(value)
    if not math.isfinite(number):
        raise BriefError(f"column {column} has an invalid type")
    return number


def _phase_string(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _record_id(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _optional_int(value: object, column: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise BriefError(f"column {column} has an invalid type")
    return value


def _hours(value: object, column: str) -> float | None:
    seconds = _optional_float(value, column)
    if seconds is None:
        return None
    return seconds / 3600.0


def _minutes(value: object, column: str) -> float | None:
    seconds = _optional_float(value, column)
    if seconds is None:
        return None
    return seconds / 60.0


def _bed_min(moment: datetime | None) -> float | None:
    if moment is None:
        return None
    minutes = moment.hour * 60 + moment.minute + moment.second / 60.0
    return (minutes - 18 * 60) % 1440


def _wake_min(moment: datetime | None) -> float | None:
    if moment is None:
        return None
    return moment.hour * 60 + moment.minute + moment.second / 60.0
