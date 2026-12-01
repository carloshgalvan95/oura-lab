"""Private analytics settings for the brief engine.

Sleep targets and optional file paths load from the JSON file named by
``OURA_LAB_ANALYTICS_FILE``. That file stays outside this repository. A
missing file is an error. This module has no personal default targets.
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import date
from pathlib import Path

from oura_lab.config import ConfigError

ANALYTICS_FILE_ENV = "OURA_LAB_ANALYTICS_FILE"

_TOP_KEYS = frozenset(
    {
        "weekday_sleep_target_hours",
        "weekend_sleep_target_hours",
        "mad_floors",
        "protocol_path",
        "correction_notes_path",
        "late_habit_hour",
        "long_nap_hours",
        "tag_names",
        "sensitive_tag_codes",
        "late_window_codes",
        "scheduled_cycle",
        "named_periods",
        "forecast_log_path",
        "state_path",
        "weight_log_path",
        "usable_variance",
    }
)
_CYCLE_KEYS = frozenset({"weekday", "hour", "steps", "tag_code", "comment_pattern"})
_STEP_KEYS = frozenset({"from", "amount"})
_PERIOD_KEYS = frozenset({"id", "end"})


@dataclass(frozen=True, slots=True)
class MadFloors:
    """Minimum scale for a robust z-score, by series name.

    The scale is ``max(1.4826 * MAD, floor)``. A floor is a positive number.
    These defaults are generic. They are not a person's targets.
    """

    hrv: float = 2.0
    rhr_min: float = 1.0
    readiness: float = 3.0
    temp: float = 0.2
    night_h: float = 0.5
    total_h: float = 0.5
    lat_min: float = 5.0
    stress_high_min: float = 20.0
    recovery_high_min: float = 20.0
    bed_min: float = 20.0


@dataclass(frozen=True, slots=True)
class CycleStep:
    """One configured amount, used from ``start`` onward."""

    start: date
    amount: float


@dataclass(frozen=True, slots=True)
class ScheduledCycle:
    """A repeating event used only for the cycle chart.

    ``weekday`` is 0 for Monday through 6 for Sunday. ``hour`` is the local
    hour of an assumed event when no matching tag is stored. ``tag_code`` and
    ``comment_pattern`` are optional markers. The comment pattern is a
    case-insensitive substring, not a regular expression. Amounts are
    configuration levels. They are not medical advice.
    """

    weekday: int
    hour: int
    steps: tuple[CycleStep, ...]
    tag_code: str | None
    comment_pattern: str | None


@dataclass(frozen=True, slots=True)
class NamedPeriod:
    """An id and an end date for a pre/post count."""

    id: str
    end: date


@dataclass(frozen=True, slots=True)
class AnalyticsConfig:
    """Settings the brief needs from the private analytics file.

    ``protocol_path`` and ``correction_notes_path`` are optional. When they
    are absent, the experiment block and the sleep-correction step are skipped.
    Habit names, the cycle, and the optional log paths have no personal
    defaults. ``late_habit_hour`` and ``long_nap_hours`` are generic cutoffs.
    """

    weekday_sleep_target_hours: float
    weekend_sleep_target_hours: float
    mad_floors: MadFloors
    protocol_path: Path | None
    correction_notes_path: Path | None
    late_habit_hour: int = 15
    long_nap_hours: float = 0.75
    tag_names: dict[str, str] = field(default_factory=dict)
    sensitive_tag_codes: tuple[str, ...] = ()
    late_window_codes: tuple[str, ...] = ()
    scheduled_cycle: ScheduledCycle | None = None
    named_periods: tuple[NamedPeriod, ...] = ()
    forecast_log_path: Path | None = None
    state_path: Path | None = None
    weight_log_path: Path | None = None
    usable_variance: bool | None = None


def load_json_value(path: Path, label: str) -> object:
    """Read a private JSON file.

    Args:
        path: File path. It is not included in the error text.
        label: Short name used in the error, such as ``analytics``.

    Returns:
        The parsed JSON value.

    Raises:
        ConfigError: When the file cannot be read or is not JSON.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise ConfigError(f"cannot read the {label} file") from None
    try:
        loaded: object = json.loads(text)
    except json.JSONDecodeError:
        raise ConfigError(f"{label} file is not valid JSON") from None
    return loaded


def load_analytics(environ: Mapping[str, str] | None = None) -> AnalyticsConfig:
    """Load the private analytics file named by the environment.

    Args:
        environ: A mapping to read instead of the process environment.

    Returns:
        Targets, MAD floors, and optional private paths.

    Raises:
        ConfigError: When the variable is unset, the file is missing, or the
            object is not usable.
    """
    env = os.environ if environ is None else environ
    raw = env.get(ANALYTICS_FILE_ENV)
    if raw is None or raw.strip() == "":
        raise ConfigError(f"{ANALYTICS_FILE_ENV} is required")
    path = Path(raw.strip())
    if not path.is_file():
        raise ConfigError("analytics file is missing")
    return _parse_analytics(load_json_value(path, "analytics"))


def _parse_analytics(loaded: object) -> AnalyticsConfig:
    mapping = _object(loaded, "analytics file")
    unknown = set(mapping) - _TOP_KEYS
    if unknown:
        name = sorted(unknown)[0]
        raise ConfigError(f"analytics file has unknown key '{name}'")
    if "weekday_sleep_target_hours" not in mapping:
        raise ConfigError("analytics file is missing weekday_sleep_target_hours")
    if "weekend_sleep_target_hours" not in mapping:
        raise ConfigError("analytics file is missing weekend_sleep_target_hours")
    return AnalyticsConfig(
        weekday_sleep_target_hours=_positive(
            mapping["weekday_sleep_target_hours"],
            "weekday_sleep_target_hours",
        ),
        weekend_sleep_target_hours=_positive(
            mapping["weekend_sleep_target_hours"],
            "weekend_sleep_target_hours",
        ),
        mad_floors=_floors(mapping.get("mad_floors")),
        protocol_path=_optional_path(mapping.get("protocol_path"), "protocol_path"),
        correction_notes_path=_optional_path(
            mapping.get("correction_notes_path"),
            "correction_notes_path",
        ),
        late_habit_hour=_bounded_int(
            15 if "late_habit_hour" not in mapping else mapping["late_habit_hour"],
            "late_habit_hour",
            23,
        ),
        long_nap_hours=_positive(
            0.75 if "long_nap_hours" not in mapping else mapping["long_nap_hours"],
            "long_nap_hours",
        ),
        tag_names=_tag_names(mapping.get("tag_names")),
        sensitive_tag_codes=_string_list(
            mapping.get("sensitive_tag_codes"),
            "sensitive_tag_codes",
        ),
        late_window_codes=_string_list(mapping.get("late_window_codes"), "late_window_codes"),
        scheduled_cycle=_cycle(mapping.get("scheduled_cycle")),
        named_periods=_periods(mapping.get("named_periods")),
        forecast_log_path=_optional_path(mapping.get("forecast_log_path"), "forecast_log_path"),
        state_path=_optional_path(mapping.get("state_path"), "state_path"),
        weight_log_path=_optional_path(mapping.get("weight_log_path"), "weight_log_path"),
        usable_variance=_optional_bool(mapping.get("usable_variance"), "usable_variance"),
    )


def _floors(value: object) -> MadFloors:
    if value is None:
        return MadFloors()
    mapping = _object(value, "mad_floors")
    known = {item.name for item in fields(MadFloors)}
    unknown = set(mapping) - known
    if unknown:
        name = sorted(unknown)[0]
        raise ConfigError(f"mad_floors has unknown key '{name}'")
    current = MadFloors()
    values = {item.name: getattr(current, item.name) for item in fields(MadFloors)}
    for key, item in mapping.items():
        values[key] = _positive(item, f"mad_floors.{key}")
    return MadFloors(**values)


def _cycle(value: object) -> ScheduledCycle | None:
    if value is None:
        return None
    mapping = _object(value, "scheduled_cycle")
    unknown = set(mapping) - _CYCLE_KEYS
    if unknown:
        name = sorted(unknown)[0]
        raise ConfigError(f"scheduled_cycle has unknown key '{name}'")
    if "weekday" not in mapping or "hour" not in mapping or "steps" not in mapping:
        raise ConfigError("scheduled_cycle needs weekday, hour, and steps")
    return ScheduledCycle(
        weekday=_bounded_int(mapping["weekday"], "scheduled_cycle.weekday", 6),
        hour=_bounded_int(mapping["hour"], "scheduled_cycle.hour", 23),
        steps=_steps(mapping["steps"]),
        tag_code=_optional_text(mapping.get("tag_code"), "scheduled_cycle.tag_code"),
        comment_pattern=_optional_text(
            mapping.get("comment_pattern"),
            "scheduled_cycle.comment_pattern",
        ),
    )


def _steps(value: object) -> tuple[CycleStep, ...]:
    if not isinstance(value, list):
        raise ConfigError("scheduled_cycle.steps must be a list")
    steps: list[CycleStep] = []
    for item in value:
        mapping = _object(item, "scheduled_cycle step")
        unknown = set(mapping) - _STEP_KEYS
        if unknown:
            name = sorted(unknown)[0]
            raise ConfigError(f"scheduled_cycle step has unknown key '{name}'")
        if "from" not in mapping or "amount" not in mapping:
            raise ConfigError("scheduled_cycle step needs from and amount")
        steps.append(
            CycleStep(
                start=_iso_date(mapping["from"], "scheduled_cycle step from"),
                amount=_finite(mapping["amount"], "scheduled_cycle step amount"),
            )
        )
    return tuple(steps)


def _periods(value: object) -> tuple[NamedPeriod, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError("named_periods must be a list")
    periods: list[NamedPeriod] = []
    for item in value:
        mapping = _object(item, "named period")
        unknown = set(mapping) - _PERIOD_KEYS
        if unknown:
            name = sorted(unknown)[0]
            raise ConfigError(f"named period has unknown key '{name}'")
        if "id" not in mapping or "end" not in mapping:
            raise ConfigError("named period needs id and end")
        period_id = mapping["id"]
        if not isinstance(period_id, str) or period_id.strip() == "":
            raise ConfigError("named period id must be a string")
        periods.append(
            NamedPeriod(
                id=period_id.strip(),
                end=_iso_date(mapping["end"], "named period end"),
            )
        )
    return tuple(periods)


def _tag_names(value: object) -> dict[str, str]:
    if value is None:
        return {}
    mapping = _object(value, "tag_names")
    names: dict[str, str] = {}
    for key, item in mapping.items():
        if key.strip() == "" or not isinstance(item, str) or item.strip() == "":
            raise ConfigError("tag_names entries must be non-empty strings")
        names[key] = item.strip()
    return names


def _string_list(value: object, label: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ConfigError(f"{label} must be a list of strings")
    items: list[str] = []
    for item in value:
        if not isinstance(item, str) or item.strip() == "":
            raise ConfigError(f"{label} must be a list of strings")
        items.append(item.strip())
    return tuple(items)


def _optional_text(value: object, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be a string")
    text = value.strip()
    if text == "":
        return None
    return text


def _optional_bool(value: object, label: str) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ConfigError(f"{label} must be a boolean")
    return value


def _bounded_int(value: object, label: str, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{label} must be an integer")
    if isinstance(value, float) and not value.is_integer():
        raise ConfigError(f"{label} must be an integer")
    number = int(value)
    if number < 0 or number > high:
        raise ConfigError(f"{label} must be from 0 to {high}")
    return number


def _finite(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{label} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ConfigError(f"{label} must be a finite number")
    return number


def _iso_date(value: object, label: str) -> date:
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be a date string")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ConfigError(f"{label} must be a date string") from None


def _optional_path(value: object, label: str) -> Path | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be a string")
    text = value.strip()
    if text == "":
        return None
    return Path(text)


def _positive(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{label} must be a number")
    number = float(value)
    if not math.isfinite(number) or number <= 0.0:
        raise ConfigError(f"{label} must be a positive number")
    return number


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a JSON object")
    mapping: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ConfigError(f"{label} keys must be strings")
        mapping[key] = item
    return mapping
