"""Read-only coverage of the local warehouse.

Each collection reports a row count and, when it has a day grain, the first
day, the last day, the calendar dates missing inside that span, and how many
days have passed since the last day. A missing day is a gap. Nothing is
filled in. ``sync_log`` is reported separately.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.brief.frame import BriefError, open_warehouse
from oura_lab.endpoints import ENDPOINTS, Endpoint

_SYNC_LOG = "sync_log"


class WarehouseError(Exception):
    """Raised when the warehouse is missing or the schema cannot be read."""


@dataclass(frozen=True, slots=True)
class CollectionCoverage:
    """Coverage of one collection table.

    ``missing_days`` is None when the table has no day grain or no dated rows.
    An empty tuple means the span has no gaps. ``freshness_days`` is None when
    there is no last day.
    """

    table: str
    rows: int
    first: date | None
    last: date | None
    missing_days: tuple[date, ...] | None
    freshness_days: int | None

    def as_dict(self) -> dict[str, object]:
        """Return the JSON object for this collection."""
        return {
            "table": self.table,
            "rows": self.rows,
            "first": _iso(self.first),
            "last": _iso(self.last),
            "missing_days": None
            if self.missing_days is None
            else [_iso(item) for item in self.missing_days],
            "freshness_days": self.freshness_days,
        }


@dataclass(frozen=True, slots=True)
class SyncLogCoverage:
    """Row count and the first and last ``run_at`` dates in ``sync_log``."""

    rows: int
    first: date | None
    last: date | None

    def as_dict(self) -> dict[str, object]:
        """Return the JSON object for ``sync_log``."""
        return {"rows": self.rows, "first": _iso(self.first), "last": _iso(self.last)}


@dataclass(frozen=True, slots=True)
class CoverageReport:
    """The coverage report for one local day."""

    today: date
    collections: tuple[CollectionCoverage, ...]
    sync_log: SyncLogCoverage

    def as_dict(self) -> dict[str, object]:
        """Return the JSON object for the whole report."""
        return {
            "today": self.today.isoformat(),
            "collections": [item.as_dict() for item in self.collections],
            "sync_log": self.sync_log.as_dict(),
        }


def collect_coverage(database: Path, timezone: ZoneInfo, *, today: date) -> CoverageReport:
    """Read coverage from a warehouse.

    Args:
        database: Path to ``oura.duckdb``.
        timezone: Zone used to turn timestamps into dates.
        today: The local date freshness is measured against.

    Returns:
        One report. Collections follow the endpoint registry order.

    Raises:
        WarehouseError: When the file is missing or a table cannot be read.
    """
    try:
        connection = open_warehouse(database)
    except BriefError as exc:
        raise WarehouseError(str(exc)) from None
    try:
        collections = tuple(
            _collection(connection, endpoint, timezone, today) for endpoint in ENDPOINTS
        )
        sync_log = _sync_log(connection, timezone)
    except duckdb.Error:
        raise WarehouseError("warehouse schema cannot be read") from None
    finally:
        connection.close()
    return CoverageReport(today=today, collections=collections, sync_log=sync_log)


def render_text(report: CoverageReport) -> str:
    """Return the line-oriented report.

    Args:
        report: A coverage report.

    Returns:
        One line per collection, then one ``sync_log`` line.
    """
    lines = [f"today {report.today.isoformat()}"]
    lines.extend(_collection_line(item) for item in report.collections)
    lines.append(
        "sync_log "
        f"rows={report.sync_log.rows} first={_token(report.sync_log.first)} "
        f"last={_token(report.sync_log.last)}"
    )
    return "\n".join(lines) + "\n"


def render_json(report: CoverageReport) -> str:
    """Return the report as one JSON document.

    Args:
        report: A coverage report.

    Returns:
        JSON text ending in a newline. Dates are ISO strings.
    """
    return json.dumps(report.as_dict(), ensure_ascii=False, indent=2) + "\n"


def _collection(
    connection: duckdb.DuckDBPyConnection,
    endpoint: Endpoint,
    timezone: ZoneInfo,
    today: date,
) -> CollectionCoverage:
    rows = _count(connection, endpoint.name)
    column = endpoint.date_column()
    if endpoint.kind == "datetime":
        column = "timestamp"
    if column is None:
        return CollectionCoverage(endpoint.name, rows, None, None, None, None)
    present = _days(connection, endpoint.name, column, timezone)
    if not present:
        return CollectionCoverage(endpoint.name, rows, None, None, None, None)
    first = min(present)
    last = max(present)
    missing = _gaps(present, first, last)
    return CollectionCoverage(
        table=endpoint.name,
        rows=rows,
        first=first,
        last=last,
        missing_days=missing,
        freshness_days=(today - last).days,
    )


def _sync_log(connection: duckdb.DuckDBPyConnection, timezone: ZoneInfo) -> SyncLogCoverage:
    fetched = connection.execute(
        f"SELECT count(*), min(run_at), max(run_at) FROM {_quote(_SYNC_LOG)}"
    ).fetchall()
    row = fetched[0]
    count = int(row[0])
    return SyncLogCoverage(
        rows=count,
        first=_as_date(row[1], timezone),
        last=_as_date(row[2], timezone),
    )


def _count(connection: duckdb.DuckDBPyConnection, table: str) -> int:
    fetched = connection.execute(f"SELECT count(*) FROM {_quote(table)}").fetchall()
    return int(fetched[0][0])


def _days(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    column: str,
    timezone: ZoneInfo,
) -> set[date]:
    fetched = connection.execute(
        f"SELECT {_quote(column)} FROM {_quote(table)} WHERE {_quote(column)} IS NOT NULL"
    ).fetchall()
    found: set[date] = set()
    for row in fetched:
        parsed = _as_date(row[0], timezone)
        if parsed is not None:
            found.add(parsed)
    return found


def _gaps(present: set[date], first: date, last: date) -> tuple[date, ...]:
    missing: list[date] = []
    cursor = first
    while cursor <= last:
        if cursor not in present:
            missing.append(cursor)
        cursor += timedelta(days=1)
    return tuple(missing)


def _as_date(value: object, timezone: ZoneInfo) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.astimezone(timezone).date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return _timestamp_day(value, timezone)
    return None


def _timestamp_day(value: str, timezone: ZoneInfo) -> date | None:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone)
    return parsed.astimezone(timezone).date()


def _collection_line(item: CollectionCoverage) -> str:
    missing = "null" if item.missing_days is None else str(len(item.missing_days))
    if item.missing_days is None:
        listed = ""
    else:
        dates = ",".join(_iso(day) or "" for day in item.missing_days)
        listed = f" [{dates}]"
    return (
        f"{item.table} rows={item.rows} first={_token(item.first)} last={_token(item.last)} "
        f"missing={missing}{listed} freshness_days={_token(item.freshness_days)}"
    )


def _quote(name: str) -> str:
    if not name.isidentifier():
        raise WarehouseError("warehouse schema cannot be read")
    return f'"{name}"'


def _iso(value: date | None) -> str | None:
    if value is None:
        return None
    return value.isoformat()


def _token(value: date | int | None) -> str:
    if value is None:
        return "null"
    if isinstance(value, date):
        return value.isoformat()
    return str(value)
