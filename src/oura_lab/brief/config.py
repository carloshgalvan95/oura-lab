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
from dataclasses import dataclass, fields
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
    }
)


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
class AnalyticsConfig:
    """Settings the brief needs from the private analytics file.

    ``protocol_path`` and ``correction_notes_path`` are optional. When they
    are absent, the experiment block and the sleep-correction step are skipped.
    """

    weekday_sleep_target_hours: float
    weekend_sleep_target_hours: float
    mad_floors: MadFloors
    protocol_path: Path | None
    correction_notes_path: Path | None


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
