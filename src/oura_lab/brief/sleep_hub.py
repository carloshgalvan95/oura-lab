"""Raw sleep facts for the personal hub snapshot (ADR 0019).

The hub reads the primary night of each day with the same selection rule as
the brief frame, the naps the frame already counts, and the optional bedtime
window Oura reports in ``sleep_time``. It carries facts, not scores. A missing
value stays missing and is never replaced by zero.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

import duckdb

from oura_lab.brief.frame import DayRow
from oura_lab.storage import optional_columns
from oura_lab.validate import EARLY_BELOW

SLEEP_DOMAIN_ID = "sleep"
HUB_NIGHTS = 90
HYPNOGRAM_NIGHTS = 28
HYPNOGRAM_STEP_MIN = 5
PHASE_PATTERN = re.compile(r"^[1-4]+$")
_MAX_OFFSET_SECONDS = 86400


@dataclass(frozen=True, slots=True)
class OptimalWindow:
    """The bedtime window Oura reports for one day.

    Both values are minutes from local midnight. A negative value is before
    midnight.
    """

    start_min: int
    end_min: int


def load_optimal_windows(connection: duckdb.DuckDBPyConnection) -> dict[date, OptimalWindow]:
    """Read ``sleep_time`` windows by day. A missing table or column gives none.

    Args:
        connection: An open DuckDB connection. This function only reads.

    Returns:
        The latest usable window of each day.
    """
    if len(optional_columns(connection, "sleep_time", ("day", "optimal_bedtime"))) != 2:
        return {}
    cursor = connection.execute(
        'SELECT "day", "optimal_bedtime" FROM "sleep_time" ORDER BY "day", "id"'
    )
    found: dict[date, OptimalWindow] = {}
    for day, raw in cursor.fetchall():
        window = _window(raw)
        if window is not None and isinstance(day, date):
            found[day.date() if isinstance(day, datetime) else day] = window
    return found


def sleep_domain(
    rows: Sequence[DayRow],
    windows: Mapping[date, OptimalWindow],
) -> dict[str, object] | None:
    """Build the ``domains.sleep`` object for the latest nights.

    Args:
        rows: Valid nights, oldest first. Only the latest 90 are carried.
        windows: Oura-reported windows by day. Days without one stay null.

    Returns:
        The domain object, or None when there is no night.
    """
    nights = list(rows[-HUB_NIGHTS:])
    if not nights:
        return None
    count = len(nights)
    first_hypnogram = count - HYPNOGRAM_NIGHTS
    hypnogram: list[str | None] = [
        _phase(row.phase_5_min) if position >= first_hypnogram else None
        for position, row in enumerate(nights)
    ]
    domain: dict[str, object] = {
        "id": SLEEP_DOMAIN_ID,
        "n": count,
        "early": count < EARLY_BELOW,
        "days": [row.day.isoformat() for row in nights],
        "title": "Sleep",
        "caption": _caption(count),
        "total_sleep_min": [_minutes(row.night_h) for row in nights],
        "bedtime_start": [_clock(row.bedtime_start) for row in nights],
        "bedtime_end": [_clock(row.bedtime_end) for row in nights],
        "latency_min": [_round(row.lat_min) for row in nights],
        "deep_min": [_minutes(row.deep_h) for row in nights],
        "rem_min": [_minutes(row.rem_h) for row in nights],
        "light_min": [_minutes(row.light_h) for row in nights],
        "awake_min": [_minutes(row.awake_h) for row in nights],
        "nap_count": [len(row.naps) for row in nights],
        "nap_min": [_minutes(row.nap_h) for row in nights],
    }
    efficiency = [_round(row.efficiency_pct) for row in nights]
    starts = [_window_value(windows.get(row.day), "start_min") for row in nights]
    ends = [_window_value(windows.get(row.day), "end_min") for row in nights]
    for key, series in (
        ("efficiency_pct", efficiency),
        ("oura_window_start_min", starts),
        ("oura_window_end_min", ends),
    ):
        if any(item is not None for item in series):
            domain[key] = series
    if any(item is not None for item in hypnogram):
        domain["hypnogram"] = hypnogram
        domain["hypnogram_step_min"] = HYPNOGRAM_STEP_MIN
    return domain


def _caption(count: int) -> str:
    text = f"n {count} nights in this window."
    return f"{text} Early signal." if count < EARLY_BELOW else text


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), 1)


def _minutes(hours: float | None) -> float | None:
    return None if hours is None else round(hours * 60.0, 1)


def _clock(moment: datetime | None) -> str | None:
    return None if moment is None else moment.isoformat(timespec="minutes")


def _phase(value: str | None) -> str | None:
    if value is None or PHASE_PATTERN.fullmatch(value) is None:
        return None
    return value


def _window_value(window: OptimalWindow | None, field: str) -> int | None:
    if window is None:
        return None
    return window.start_min if field == "start_min" else window.end_min


def _window(raw: object) -> OptimalWindow | None:
    loaded: object = raw
    if isinstance(raw, str):
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError:
            return None
    if not isinstance(loaded, dict):
        return None
    start = _offset_minutes(loaded.get("start_offset"))
    end = _offset_minutes(loaded.get("end_offset"))
    if start is None or end is None:
        return None
    return OptimalWindow(start_min=start, end_min=end)


def _offset_minutes(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if abs(value) > _MAX_OFFSET_SECONDS:
        return None
    return round(value / 60.0)
