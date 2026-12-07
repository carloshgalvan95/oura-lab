"""Optional weight trend.

Profile rows contribute ``weight`` and the date of ``synced_at``. That date
is the sync day, not a weigh-in day. A private log can add ``{day, kg}``
points. The same day keeps the log point. Nothing is written back.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.brief.config import load_json_value
from oura_lab.brief.frame import BriefError
from oura_lab.config import ConfigError
from oura_lab.stats import theil_sen

_MIN_FIT = 3
_BOOTSTRAPS = 400
_SEED = 11
WEIGHT_CI_LEVEL = 0.80
WEIGHT_CI_LOW_FRACTION = (1.0 - WEIGHT_CI_LEVEL) / 2.0
WEIGHT_CI_HIGH_FRACTION = 1.0 - (1.0 - WEIGHT_CI_LEVEL) / 2.0
_LOG_KEYS = frozenset({"day", "kg"})


@dataclass(frozen=True, slots=True)
class WeightPoint:
    """One weight reading."""

    day: date
    kg: float
    from_profile: bool


@dataclass(frozen=True, slots=True)
class WeightReadout:
    """Theil-Sen slope on days since the first point, scaled to a week."""

    points: tuple[WeightPoint, ...]
    weekly_slope: float | None
    low: float | None
    high: float | None
    profile_note: bool

    @property
    def n(self) -> int:
        """Return the number of points."""
        return len(self.points)

    @property
    def early(self) -> bool:
        """Return True when the series is shorter than 14 points."""
        return self.n < 14


def load_profile_weight(
    connection: duckdb.DuckDBPyConnection,
    timezone: ZoneInfo,
) -> tuple[WeightPoint, ...]:
    """Read profile weight and the sync day. Email and other fields are not read.

    Args:
        connection: An open DuckDB connection.
        timezone: Zone for a naive ``synced_at``.

    Returns:
        One point per stored weight. A missing table yields no points.

    Raises:
        BriefError: When a stored value has an unexpected type.
    """
    rows = _fetch_profile(connection)
    if rows is None:
        return ()
    points: list[WeightPoint] = []
    for row in rows:
        kg = _kg(row.get("weight"))
        if kg is None:
            continue
        day = _sync_day(row.get("synced_at"), timezone)
        if day is None:
            continue
        points.append(WeightPoint(day=day, kg=kg, from_profile=True))
    return tuple(points)


def load_weight_log(path: Path | None) -> tuple[WeightPoint, ...]:
    """Read a private weight log.

    Args:
        path: JSON list of ``day`` and ``kg``. None skips the log.

    Returns:
        Log points. An absent path returns an empty tuple.

    Raises:
        ConfigError: When the file is missing or not the expected list.
    """
    if path is None:
        return ()
    if not path.is_file():
        raise ConfigError("weight log is missing")
    loaded = load_json_value(path, "weight log")
    if not isinstance(loaded, list):
        raise ConfigError("weight log must be a list")
    points: list[WeightPoint] = []
    for item in loaded:
        if not isinstance(item, dict):
            raise ConfigError("weight log entry must be a JSON object")
        unknown = set(item) - _LOG_KEYS
        if unknown:
            name = sorted(str(key) for key in unknown)[0]
            raise ConfigError(f"weight log entry has unknown key '{name}'")
        if "day" not in item or "kg" not in item:
            raise ConfigError("weight log entry needs day and kg")
        points.append(
            WeightPoint(
                day=_log_day(item["day"]),
                kg=_required_kg(item["kg"]),
                from_profile=False,
            )
        )
    return tuple(points)


def merge_weight(
    profile: Sequence[WeightPoint],
    log: Sequence[WeightPoint],
) -> WeightReadout | None:
    """Fit a weekly slope when the series is long enough.

    Args:
        profile: Points whose date is the sync day.
        log: Explicit readings. These replace a profile point on the same day.

    Returns:
        The series and slope, or None when there are no points.
    """
    merged: dict[date, WeightPoint] = {}
    for point in profile:
        merged[point.day] = point
    for point in log:
        merged[point.day] = point
    if not merged:
        return None
    points = tuple(merged[day] for day in sorted(merged))
    profile_note = any(point.from_profile for point in points)
    slope, low, high = _fit(points)
    return WeightReadout(
        points=points,
        weekly_slope=slope,
        low=low,
        high=high,
        profile_note=profile_note,
    )


def _fit(points: Sequence[WeightPoint]) -> tuple[float | None, float | None, float | None]:
    distinct = {point.day for point in points}
    if len(points) < _MIN_FIT or len(distinct) < _MIN_FIT:
        return None, None, None
    origin = points[0].day
    xs = [float((point.day - origin).days) for point in points]
    ys = [point.kg for point in points]
    fit = theil_sen(xs, ys)
    # Distinct days always produce a pairwise slope.
    weekly = cast(float, fit.slope) * 7.0
    low, high = _bootstrap(xs, ys)
    return weekly, low, high


def _bootstrap(xs: Sequence[float], ys: Sequence[float]) -> tuple[float | None, float | None]:
    generator = random.Random(_SEED)
    count = len(xs)
    slopes: list[float] = []
    for _ in range(_BOOTSTRAPS):
        pick = [generator.randrange(count) for _ in range(count)]
        fit = theil_sen([xs[index] for index in pick], [ys[index] for index in pick])
        if fit.slope is not None:
            slopes.append(fit.slope * 7.0)
    if not slopes:
        return None, None
    slopes.sort()
    return (
        _percentile(slopes, WEIGHT_CI_LOW_FRACTION),
        _percentile(slopes, WEIGHT_CI_HIGH_FRACTION),
    )


def _fetch_profile(connection: duckdb.DuckDBPyConnection) -> list[dict[str, object]] | None:
    probe = connection.execute(
        """
        SELECT COUNT(*) FROM information_schema.tables
        WHERE table_name = 'personal_info'
        """
    )
    found = probe.fetchone()
    if found is None or int(found[0]) == 0:
        return None
    cursor = connection.execute(
        'SELECT "weight", "synced_at" FROM "personal_info" ORDER BY "synced_at"'
    )
    rows: list[dict[str, object]] = []
    for raw in cursor.fetchall():
        rows.append({"weight": raw[0], "synced_at": raw[1]})
    return rows


def _kg(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise BriefError("column weight has an invalid type")
    number = float(value)
    if not math.isfinite(number):
        raise BriefError("column weight has an invalid type")
    return number


def _required_kg(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError("weight log kg must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ConfigError("weight log kg must be a number")
    return number


def _sync_day(value: object, timezone: ZoneInfo) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, date):
        return value
    elif isinstance(value, str):
        text = value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            raise BriefError("column synced_at is not a valid timestamp") from None
    else:
        raise BriefError("column synced_at is not a valid timestamp")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    return parsed.astimezone(timezone).date()


def _log_day(value: object) -> date:
    if not isinstance(value, str):
        raise ConfigError("weight log day must be a date string")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ConfigError("weight log day must be a date string") from None


def _percentile(ordered: Sequence[float], fraction: float) -> float:
    position = fraction * (len(ordered) - 1)
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return ordered[low]
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight
