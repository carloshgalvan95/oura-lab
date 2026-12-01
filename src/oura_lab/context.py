"""Build a daily context view from private JSON kept outside this repository.

``v_daily`` is not defined in this package. ``v_context`` is one row per day
that appears in the inputs, keyed by ``day``, so a daily series can left-join
it. A day with no input row is absent here and stays null on that join.
Missing fields on a present day stay null. Counts are never invented.

Free text is not stored. A tag may be a short label or a code. A tag that
does not fit the label rule is stored as ``unnamed``. A UUID-shaped code is
stored as ``custom-`` plus 8 hex characters, or the full 32 when two codes
share that prefix. The dose label stays a short label, and an experiment
note is a short code. Unknown keys are rejected. Values are not included
in errors.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from oura_lab.storage import StorageError, connect

_FILES = ("calendar.json", "tags.json", "weight.json", "dose.json", "experiment.json")
_LABEL = re.compile(r"^[A-Za-z0-9]+(?: [A-Za-z0-9]+)?$")
_CODE = re.compile(r"^[A-Za-z0-9]+(?:-[A-Za-z0-9]+){0,4}$")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_LABEL_MAX = 24
_TAG_MAX = 32
_CODE_MAX = 32
_UNNAMED = "unnamed"


class ContextError(ValueError):
    """Raised when a context file or the warehouse cannot be used.

    ``exit_code`` is 2 for a bad input and 3 for the database.
    """

    def __init__(self, message: str, *, exit_code: int = 2) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True, slots=True)
class ContextDay:
    """One day of context. Absent sources stay None."""

    day: date
    calendar_events: int | None = None
    calendar_minutes: int | None = None
    tags: tuple[str, ...] | None = None
    weight_kg: float | None = None
    dose_label: str | None = None
    experiment_code: str | None = None


@dataclass(frozen=True, slots=True)
class LoadedContext:
    """Context days plus how many tag values were stored as ``unnamed``."""

    days: tuple[ContextDay, ...]
    unnamed_tags: int


def load_context(directory: Path) -> LoadedContext:
    """Load every present context file in ``directory``.

    Args:
        directory: Directory of optional JSON files. A missing file means
            that source is absent.

    Returns:
        One row per day that appears in any file, oldest first, and the
        number of tag values replaced with ``unnamed``.

    Raises:
        ContextError: When the directory is missing or a file is the wrong shape.
    """
    if not directory.is_dir():
        raise ContextError("context directory is missing")
    labels = _load_tag_labels(directory)
    book = _TagBook(labels)
    by_day: dict[date, ContextDay] = {}
    _merge_calendar(_read_file(directory, "calendar.json"), by_day)
    tags_payload = _read_file(directory, "tags.json")
    _index_tags(tags_payload, book)
    _merge_tags(tags_payload, by_day, book)
    _merge_weight(_read_file(directory, "weight.json"), by_day)
    _merge_dose(_read_file(directory, "dose.json"), by_day)
    _merge_experiment(_read_file(directory, "experiment.json"), by_day)
    days = tuple(by_day[day] for day in sorted(by_day))
    return LoadedContext(days=days, unnamed_tags=book.unnamed)


def build_context_view(database: Path, directory: Path) -> tuple[int, int]:
    """Replace ``context_day`` and ``v_context`` from the JSON files.

    Args:
        database: An existing DuckDB file. This function does not create it.
        directory: Directory of context JSON files.

    Returns:
        The number of context days written, and how many tag values were
        stored as ``unnamed``.

    Raises:
        ContextError: When the database is missing or an input is invalid.
    """
    if not database.is_file():
        raise ContextError("warehouse database is missing", exit_code=3)
    loaded = load_context(directory)
    rows = loaded.days
    try:
        connection = connect(database)
    except (StorageError, duckdb.Error):
        raise ContextError("warehouse database cannot be opened", exit_code=3) from None
    try:
        _replace_view(connection, rows)
    except duckdb.Error:
        raise ContextError("warehouse schema cannot be written", exit_code=3) from None
    finally:
        connection.close()
    return len(rows), loaded.unnamed_tags


def _read_file(directory: Path, name: str) -> object | None:
    path = directory / name
    if not path.exists():
        return None
    if not path.is_file():
        raise ContextError(f"{name} cannot be read")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise ContextError(f"{name} cannot be read") from None
    try:
        loaded: object = json.loads(text)
    except json.JSONDecodeError:
        raise ContextError(f"{name} is not valid JSON") from None
    return loaded


def _days(payload: object, name: str, allowed: frozenset[str]) -> list[Mapping[str, object]]:
    if not isinstance(payload, dict):
        raise ContextError(f"{name} must be a JSON object")
    extra = set(payload) - {"days"}
    if extra:
        key = sorted(extra)[0]
        raise ContextError(f"{name} has unknown key '{key}'")
    raw = payload.get("days")
    if not isinstance(raw, list):
        raise ContextError(f"{name} days must be a list")
    rows: list[Mapping[str, object]] = []
    seen: set[date] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ContextError(f"{name} day entry must be an object")
        unknown = set(item) - allowed
        if unknown:
            key = sorted(str(value) for value in unknown)[0]
            raise ContextError(f"{name} has unknown key '{key}'")
        day = _day(item.get("day"), name)
        if day in seen:
            raise ContextError(f"{name} has a repeated day")
        seen.add(day)
        rows.append(item)
    return rows


def _merge_calendar(payload: object | None, found: dict[date, ContextDay]) -> None:
    if payload is None:
        return
    for item in _days(payload, "calendar.json", frozenset({"day", "events", "minutes"})):
        day = _day(item.get("day"), "calendar.json")
        events = _count(item.get("events"), "calendar.json", "events")
        minutes = _count(item.get("minutes"), "calendar.json", "minutes")
        current = found.get(day, ContextDay(day))
        found[day] = ContextDay(
            day=day,
            calendar_events=events,
            calendar_minutes=minutes,
            tags=current.tags,
            weight_kg=current.weight_kg,
            dose_label=current.dose_label,
            experiment_code=current.experiment_code,
        )


def _merge_tags(
    payload: object | None,
    found: dict[date, ContextDay],
    book: _TagBook,
) -> None:
    if payload is None:
        return
    for item in _days(payload, "tags.json", frozenset({"day", "tags"})):
        day = _day(item.get("day"), "tags.json")
        tags = _tag_list(item.get("tags"), book)
        current = found.get(day, ContextDay(day))
        found[day] = ContextDay(
            day=day,
            calendar_events=current.calendar_events,
            calendar_minutes=current.calendar_minutes,
            tags=tags,
            weight_kg=current.weight_kg,
            dose_label=current.dose_label,
            experiment_code=current.experiment_code,
        )


def _merge_weight(payload: object | None, found: dict[date, ContextDay]) -> None:
    if payload is None:
        return
    for item in _days(payload, "weight.json", frozenset({"day", "kg"})):
        day = _day(item.get("day"), "weight.json")
        kg = _kg(item.get("kg"))
        current = found.get(day, ContextDay(day))
        found[day] = ContextDay(
            day=day,
            calendar_events=current.calendar_events,
            calendar_minutes=current.calendar_minutes,
            tags=current.tags,
            weight_kg=kg,
            dose_label=current.dose_label,
            experiment_code=current.experiment_code,
        )


def _merge_dose(payload: object | None, found: dict[date, ContextDay]) -> None:
    if payload is None:
        return
    for item in _days(payload, "dose.json", frozenset({"day", "label"})):
        day = _day(item.get("day"), "dose.json")
        label = _label(item.get("label"), "dose.json")
        current = found.get(day, ContextDay(day))
        found[day] = ContextDay(
            day=day,
            calendar_events=current.calendar_events,
            calendar_minutes=current.calendar_minutes,
            tags=current.tags,
            weight_kg=current.weight_kg,
            dose_label=label,
            experiment_code=current.experiment_code,
        )


def _merge_experiment(payload: object | None, found: dict[date, ContextDay]) -> None:
    if payload is None:
        return
    for item in _days(payload, "experiment.json", frozenset({"day", "code"})):
        day = _day(item.get("day"), "experiment.json")
        code = _code(item.get("code"))
        current = found.get(day, ContextDay(day))
        found[day] = ContextDay(
            day=day,
            calendar_events=current.calendar_events,
            calendar_minutes=current.calendar_minutes,
            tags=current.tags,
            weight_kg=current.weight_kg,
            dose_label=current.dose_label,
            experiment_code=code,
        )


def _replace_view(connection: duckdb.DuckDBPyConnection, rows: tuple[ContextDay, ...]) -> None:
    connection.execute("DROP VIEW IF EXISTS v_context")
    connection.execute("DROP TABLE IF EXISTS context_day")
    connection.execute(
        """
        CREATE TABLE context_day (
            day DATE PRIMARY KEY,
            calendar_events INTEGER,
            calendar_minutes INTEGER,
            tags VARCHAR,
            weight_kg DOUBLE,
            dose_label VARCHAR,
            experiment_code VARCHAR
        )
        """
    )
    for item in rows:
        tags = None if item.tags is None else json.dumps(list(item.tags), ensure_ascii=False)
        connection.execute(
            """
            INSERT INTO context_day (
                day, calendar_events, calendar_minutes, tags,
                weight_kg, dose_label, experiment_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                item.day,
                item.calendar_events,
                item.calendar_minutes,
                tags,
                item.weight_kg,
                item.dose_label,
                item.experiment_code,
            ],
        )
    connection.execute(
        """
        CREATE VIEW v_context AS
        SELECT day, calendar_events, calendar_minutes, tags,
               weight_kg, dose_label, experiment_code
        FROM context_day
        """
    )


def _day(value: object, name: str) -> date:
    if not isinstance(value, str):
        raise ContextError(f"{name} day must be a date")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ContextError(f"{name} day must be a date") from None


def _count(value: object, name: str, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ContextError(f"{name} {field} must be a non-negative integer")
    return value


def _kg(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ContextError("weight.json kg must be a positive number")
    number = float(value)
    if number <= 0.0 or number != number or number in {float("inf"), float("-inf")}:
        raise ContextError("weight.json kg must be a positive number")
    return number


class _TagBook:
    """Resolves tag codes for one run. UUID aliases do not depend on order."""

    def __init__(self, labels: Mapping[str, str]) -> None:
        self._labels = labels
        self.unnamed = 0
        self._seen: set[str] = set()
        self._uuid_alias: dict[str, str] = {}

    def note(self, value: object) -> None:
        """Remember a UUID so colliding prefixes can share one rule."""
        if not isinstance(value, str) or value in self._labels:
            return
        if _UUID.fullmatch(value) is None:
            return
        self._seen.add(value.casefold().replace("-", ""))

    def prepare(self) -> None:
        """Assign ``custom-`` plus 8 hex characters, or all 32 on a shared prefix."""
        groups: dict[str, list[str]] = {}
        for hex_chars in self._seen:
            groups.setdefault(hex_chars[:8], []).append(hex_chars)
        for prefix, members in groups.items():
            use_full = len(members) > 1
            for hex_chars in members:
                body = hex_chars if use_full else prefix
                self._uuid_alias[hex_chars] = "custom-" + body

    def resolve(self, value: object) -> str:
        """Return the stored tag. Invalid values become ``unnamed``."""
        if isinstance(value, str):
            mapped = self._labels.get(value)
            if mapped is not None:
                return mapped
            if _UUID.fullmatch(value) is not None:
                key = value.casefold().replace("-", "")
                return self._uuid_alias[key]
            if _valid_tag(value):
                return value
        self.unnamed += 1
        return _UNNAMED


def _index_tags(payload: object | None, book: _TagBook) -> None:
    if isinstance(payload, dict):
        raw = payload.get("days")
        if isinstance(raw, list):
            for item in raw:
                if not isinstance(item, dict):
                    continue
                tags = item.get("tags")
                if not isinstance(tags, list):
                    continue
                for tag in tags:
                    book.note(tag)
    book.prepare()


def _load_tag_labels(directory: Path) -> dict[str, str]:
    payload = _read_file(directory, "tag_labels.json")
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise ContextError("tag_labels.json must be a JSON object")
    extra = set(payload) - {"labels"}
    if extra:
        key = sorted(str(item) for item in extra)[0]
        raise ContextError(f"tag_labels.json has unknown key '{key}'")
    raw = payload.get("labels")
    if not isinstance(raw, dict):
        raise ContextError("tag_labels.json labels must be an object")
    labels: dict[str, str] = {}
    for code, label in raw.items():
        if not isinstance(code, str) or code.strip() == "":
            raise ContextError("tag_labels.json has an invalid code")
        if not isinstance(label, str) or not _valid_tag(label):
            raise ContextError("tag_labels.json has an invalid label")
        labels[code] = label
    return labels


def _tag_list(value: object, book: _TagBook) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ContextError("tags.json tags must be a list")
    return tuple(book.resolve(item) for item in value)


def _valid_tag(value: str) -> bool:
    if value == "" or len(value) > _TAG_MAX:
        return False
    for char in value:
        if char.isalpha() or char.isdigit() or char in " -_":
            continue
        return False
    return True


def _label(value: object, name: str) -> str:
    if not isinstance(value, str) or len(value) > _LABEL_MAX or _LABEL.fullmatch(value) is None:
        raise ContextError(f"{name} has an invalid label")
    return value


def _code(value: object) -> str:
    if not isinstance(value, str) or len(value) > _CODE_MAX or _CODE.fullmatch(value) is None:
        raise ContextError("experiment.json has an invalid code")
    return value
