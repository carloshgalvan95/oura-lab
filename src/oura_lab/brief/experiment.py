"""Read an optional experiment protocol and score nap adherence.

The evaluator uses only the protocol's hour window and duration bounds. It
does not special-case a title. A missing protocol file is the caller's
signal to omit the block. A configured file that cannot be read is an error.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from oura_lab.brief.config import load_json_value
from oura_lab.brief.frame import DayRow, Frame, Nap
from oura_lab.brief.indices import median
from oura_lab.config import ConfigError

_ADHERENCE_KEYS = frozenset({"start_from_hour", "start_to_hour", "min_h", "max_h"})
_PROTOCOL_KEYS = frozenset({"id", "title", "protocol", "start", "end", "note", "adherence"})


@dataclass(frozen=True, slots=True)
class AdherenceRule:
    """The nap window that counts as adherent.

    ``start_h`` must sit in ``[start_from_hour, start_to_hour)`` and the
    duration must sit in ``[min_h, max_h]``.
    """

    start_from_hour: float
    start_to_hour: float
    min_h: float
    max_h: float


@dataclass(frozen=True, slots=True)
class Protocol:
    """The fields this engine reads from a protocol file."""

    id: str
    title: str
    protocol: str
    start: date
    end: date
    note: str | None
    adherence: AdherenceRule


@dataclass(frozen=True, slots=True)
class Slot:
    """One experiment date.

    ``adherence`` is ``ok``, ``outside``, or ``none`` on a complete day, and
    None on an incomplete day. ``lat_min`` and ``night_h`` come from the next
    valid night, when that night exists.
    """

    day: date
    adherence: str | None
    lat_min: float | None
    night_h: float | None


@dataclass(frozen=True, slots=True)
class ExperimentReadout:
    """The experiment block the brief can publish."""

    id: str
    title: str
    protocol: str
    start: date
    end: date
    note: str | None
    status: str
    day_index: int
    span: int
    slots: tuple[Slot, ...]
    baseline_lat_min: float | None
    baseline_night_h: float | None
    pre_naps: int
    eval_lat_min: float | None
    eval_night_h: float | None
    adherent: int
    tracked: int
    review: date


def load_protocol(path: Path) -> Protocol:
    """Load a protocol JSON file.

    Args:
        path: Private protocol path from the analytics file.

    Returns:
        The parsed protocol.

    Raises:
        ConfigError: When the file is missing or does not match the schema.
    """
    if not path.is_file():
        raise ConfigError("experiment protocol file is missing")
    return _parse_protocol(load_json_value(path, "experiment protocol"))


def read_experiment(protocol: Protocol, frame: Frame, today: date) -> ExperimentReadout:
    """Score the protocol against the frame.

    Args:
        protocol: A parsed protocol.
        frame: The warehouse frame.
        today: The local date used for status and completeness.

    Returns:
        Status, slots, baseline, and evaluation medians when the sample
        is large enough.
    """
    span = (protocol.end - protocol.start).days + 1
    if today < protocol.start:
        status = "pending"
        day_index = 0
    elif today <= protocol.end:
        status = "active"
        day_index = (today - protocol.start).days + 1
    else:
        status = "ended"
        day_index = span
    by_day = {row.day: row for row in frame.rows}
    valid_by_day = {row.day: row for row in frame.valid_rows}
    slots = tuple(
        _slot(protocol, by_day, valid_by_day, today, protocol.start + timedelta(days=offset))
        for offset in range(span)
    )
    baseline_nights = tuple(row for row in frame.valid_rows if row.day <= protocol.start)
    eval_end = protocol.end + timedelta(days=1)
    eval_nights = tuple(row for row in frame.valid_rows if protocol.start < row.day <= eval_end)
    evaluate = len(eval_nights) >= 5 and len(baseline_nights) > 0
    return ExperimentReadout(
        id=protocol.id,
        title=protocol.title,
        protocol=protocol.protocol,
        start=protocol.start,
        end=protocol.end,
        note=protocol.note,
        status=status,
        day_index=day_index,
        span=span,
        slots=slots,
        baseline_lat_min=_median_field(baseline_nights, "lat_min"),
        baseline_night_h=_median_field(baseline_nights, "night_h"),
        pre_naps=_pre_naps(frame.rows, protocol.start),
        eval_lat_min=_median_field(eval_nights, "lat_min") if evaluate else None,
        eval_night_h=_median_field(eval_nights, "night_h") if evaluate else None,
        adherent=sum(1 for item in slots if item.adherence == "ok"),
        tracked=sum(1 for item in slots if item.adherence is not None),
        review=protocol.end + timedelta(days=1),
    )


def _slot(
    protocol: Protocol,
    by_day: dict[date, DayRow],
    valid_by_day: dict[date, DayRow],
    today: date,
    day: date,
) -> Slot:
    nxt = valid_by_day.get(day + timedelta(days=1))
    lat = None if nxt is None else nxt.lat_min
    night_h = None if nxt is None else nxt.night_h
    if day >= today:
        return Slot(day=day, adherence=None, lat_min=lat, night_h=night_h)
    row = by_day.get(day)
    naps: Sequence[Nap] = () if row is None else row.naps
    if not naps:
        adherence = "none"
    elif any(_matches(nap, protocol.adherence) for nap in naps):
        adherence = "ok"
    else:
        adherence = "outside"
    return Slot(day=day, adherence=adherence, lat_min=lat, night_h=night_h)


def _matches(nap: Nap, rule: AdherenceRule) -> bool:
    in_hour = rule.start_from_hour <= nap.start_h < rule.start_to_hour
    in_length = rule.min_h <= nap.hours <= rule.max_h
    return in_hour and in_length


def _pre_naps(rows: Sequence[DayRow], start: date) -> int:
    return sum(len(row.naps) for row in rows if row.day < start)


def _median_field(rows: Sequence[DayRow], name: str) -> float | None:
    present: list[float] = []
    for row in rows:
        value = getattr(row, name)
        if isinstance(value, bool) or not isinstance(value, int | float):
            continue
        present.append(float(value))
    if not present:
        return None
    return median(present)


def _parse_protocol(loaded: object) -> Protocol:
    mapping = _object(loaded, "experiment protocol")
    _reject_unknown(mapping, _PROTOCOL_KEYS, "experiment protocol")
    for key in ("id", "title", "protocol", "start", "end", "adherence"):
        if key not in mapping:
            raise ConfigError(f"experiment protocol is missing {key}")
    start = _iso_date(mapping["start"], "experiment protocol start")
    end = _iso_date(mapping["end"], "experiment protocol end")
    if end < start:
        raise ConfigError("experiment protocol end is before start")
    note = mapping.get("note")
    note_text: str | None
    if note is None:
        note_text = None
    elif isinstance(note, str) and note.strip() != "":
        note_text = note
    else:
        raise ConfigError("experiment protocol note must be a non-empty string")
    return Protocol(
        id=_text(mapping["id"], "experiment protocol id"),
        title=_text(mapping["title"], "experiment protocol title"),
        protocol=_text(mapping["protocol"], "experiment protocol text"),
        start=start,
        end=end,
        note=note_text,
        adherence=_adherence(mapping["adherence"]),
    )


def _adherence(value: object) -> AdherenceRule:
    mapping = _object(value, "experiment adherence")
    _reject_unknown(mapping, _ADHERENCE_KEYS, "experiment adherence")
    for key in _ADHERENCE_KEYS:
        if key not in mapping:
            raise ConfigError(f"experiment adherence is missing {key}")
    start_from = _number(mapping["start_from_hour"], "start_from_hour")
    start_to = _number(mapping["start_to_hour"], "start_to_hour")
    min_h = _number(mapping["min_h"], "min_h")
    max_h = _number(mapping["max_h"], "max_h")
    if not 0.0 <= start_from < start_to <= 24.0:
        raise ConfigError("experiment adherence hours must be a window inside 0 to 24")
    if min_h < 0.0 or max_h < min_h:
        raise ConfigError("experiment adherence duration bounds are invalid")
    return AdherenceRule(
        start_from_hour=start_from,
        start_to_hour=start_to,
        min_h=min_h,
        max_h=max_h,
    )


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a JSON object")
    mapping: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ConfigError(f"{label} keys must be strings")
        mapping[key] = item
    return mapping


def _reject_unknown(mapping: Mapping[str, object], allowed: frozenset[str], label: str) -> None:
    unknown = set(mapping) - allowed
    if unknown:
        name = sorted(unknown)[0]
        raise ConfigError(f"{label} has unknown key '{name}'")


def _text(value: object, label: str) -> str:
    if not isinstance(value, str) or value.strip() == "":
        raise ConfigError(f"{label} must be a non-empty string")
    return value


def _iso_date(value: object, label: str) -> date:
    if not isinstance(value, str):
        raise ConfigError(f"{label} must be a date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ConfigError(f"{label} must be a date") from None


def _number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"{label} must be a number")
    number = float(value)
    if not math.isfinite(number):
        raise ConfigError(f"{label} must be a finite number")
    return number
