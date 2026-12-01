"""Coverage reports gaps and dates, and it does not invent measurements."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from oura_lab.cli import main
from oura_lab.config import DEFAULT_OVERLAP_DAYS
from oura_lab.coverage import (
    WarehouseError,
    _as_date,
    _quote,
    collect_coverage,
    render_json,
    render_text,
)
from oura_lab.storage import connect, create_schema, insert_sync_log
from oura_lab.sync import BACKFILL_START

TODAY = date(2024, 6, 10)
UTC_ZONE = ZoneInfo("UTC")


def _database(tmp_path: Path) -> Path:
    path = tmp_path / "oura.duckdb"
    connection = connect(path)
    create_schema(connection)
    connection.close()
    return path


def _sleep(path: Path, days: list[date], *, score: int | None = None) -> None:
    connection = connect(path)
    for index, day in enumerate(days):
        connection.execute(
            """
            INSERT INTO daily_sleep (id, day, score, raw, synced_at)
            VALUES (?, ?, ?, '{}', ?)
            """,
            [f"s{index}", day, score, datetime(2024, 6, 1, tzinfo=UTC)],
        )
    connection.close()


def test_default_overlap_is_three_previous_days() -> None:
    """The incremental window is today plus the previous 3 days, 4 days in all."""
    assert DEFAULT_OVERLAP_DAYS == 3
    start = TODAY - timedelta(days=DEFAULT_OVERLAP_DAYS)
    assert (TODAY - start).days == 3
    assert BACKFILL_START == date(2018, 1, 1)


def test_gaps_are_listed_and_a_missing_day_is_not_stored(tmp_path: Path) -> None:
    """A hole inside the span is a gap. The table does not gain a zero row."""
    path = _database(tmp_path)
    days = [date(2024, 6, 1), date(2024, 6, 3), date(2024, 6, 5)]
    _sleep(path, days, score=87)
    connection = connect(path)
    connection.execute(
        """
        INSERT INTO daily_sleep (id, day, raw, synced_at)
        VALUES ('extra', ?, '{}', ?)
        """,
        [date(2024, 6, 3), datetime(2024, 6, 1, tzinfo=UTC)],
    )
    connection.close()
    report = collect_coverage(path, UTC_ZONE, today=TODAY)
    sleep = next(item for item in report.collections if item.table == "daily_sleep")
    assert sleep.rows == 4
    assert sleep.first == date(2024, 6, 1)
    assert sleep.last == date(2024, 6, 5)
    assert sleep.missing_days == (date(2024, 6, 2), date(2024, 6, 4))
    assert sleep.freshness_days == 5
    connection = connect(path)
    stored = {row[0] for row in connection.execute("SELECT day FROM daily_sleep").fetchall()}
    connection.close()
    assert date(2024, 6, 2) not in stored
    text = render_text(report)
    assert "87" not in text
    assert "missing=2 [2024-06-02,2024-06-04]" in text
    payload = json.loads(render_json(report))
    assert payload["today"] == "2024-06-10"
    assert payload["collections"][0]["table"] == "daily_sleep"
    assert payload["collections"][0]["missing_days"] == ["2024-06-02", "2024-06-04"]
    ring = next(item for item in payload["collections"] if item["table"] == "ring_configuration")
    assert ring["rows"] == 0
    assert ring["first"] is None
    assert ring["missing_days"] is None
    assert ring["freshness_days"] is None
    assert payload["sync_log"]["rows"] == 0
    assert payload["sync_log"]["first"] is None


def test_datetime_days_use_the_timezone_and_a_bad_timestamp_is_skipped(tmp_path: Path) -> None:
    """A UTC timestamp can fall on the previous local day. An unreadable one is not a day."""
    path = _database(tmp_path)
    connection = connect(path)
    connection.execute(
        """
        INSERT INTO heartrate (id, timestamp, raw, synced_at) VALUES
        ('h1', '2024-06-04T02:00:00+00:00', '{}', ?),
        ('h2', 'not-a-time', '{}', ?)
        """,
        [datetime(2024, 6, 4, tzinfo=UTC), datetime(2024, 6, 4, tzinfo=UTC)],
    )
    insert_sync_log(
        connection,
        run_at=datetime(2024, 6, 4, 3, 0, tzinfo=UTC),
        endpoint="heartrate",
        rows=2,
        status="ok",
        detail=None,
    )
    connection.close()
    zone = ZoneInfo("America/Mexico_City")
    report = collect_coverage(path, zone, today=date(2024, 6, 4))
    heart = next(item for item in report.collections if item.table == "heartrate")
    assert heart.rows == 2
    assert heart.first == date(2024, 6, 3)
    assert heart.last == date(2024, 6, 3)
    assert heart.missing_days == ()
    assert heart.freshness_days == 1
    assert report.sync_log.rows == 1
    assert report.sync_log.first == date(2024, 6, 3)
    assert report.sync_log.last == date(2024, 6, 3)


def test_a_null_day_does_not_become_a_zero_date(tmp_path: Path) -> None:
    """A null day stays out of the span. An empty span has null bounds."""
    path = _database(tmp_path)
    connection = connect(path)
    connection.execute(
        """
        INSERT INTO daily_sleep (id, day, raw, synced_at)
        VALUES ('blank', NULL, '{}', ?)
        """,
        [datetime(2024, 6, 1, tzinfo=UTC)],
    )
    connection.close()
    report = collect_coverage(path, UTC_ZONE, today=TODAY)
    sleep = next(item for item in report.collections if item.table == "daily_sleep")
    assert sleep.rows == 1
    assert sleep.first is None
    assert sleep.missing_days is None
    assert sleep.freshness_days is None


def test_timestamp_parsing_covers_zulu_naive_and_junk() -> None:
    """Zulu and naive timestamps become dates. Other values do not."""
    zone = ZoneInfo("UTC")
    assert _as_date("2024-06-03T00:30:00Z", zone) == date(2024, 6, 3)
    assert _as_date("2024-06-03T12:00:00", zone) == date(2024, 6, 3)
    assert _as_date("   ", zone) is None
    assert _as_date(5, zone) is None
    assert _as_date(None, zone) is None
    with pytest.raises(WarehouseError, match="schema"):
        _quote("daily-sleep")


def test_a_missing_database_or_schema_is_an_error(tmp_path: Path) -> None:
    """A missing file and a dropped table both fail before a report is built."""
    missing = tmp_path / "oura.duckdb"
    with pytest.raises(WarehouseError, match="missing"):
        collect_coverage(missing, UTC_ZONE, today=TODAY)
    path = _database(tmp_path)
    connection = connect(path)
    connection.execute("DROP TABLE daily_sleep")
    connection.close()
    with pytest.raises(WarehouseError, match="schema"):
        collect_coverage(path, UTC_ZONE, today=TODAY)


def test_coverage_command_prints_json_and_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command is read-only, prints JSON, and uses exits 2 and 3."""
    monkeypatch.delenv("OURA_DATA_DIR", raising=False)
    assert main(["coverage"]) == 2
    assert "OURA_DATA_DIR is required" in capsys.readouterr().err
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("OURA_DATA_DIR", str(data))
    monkeypatch.setenv("OURA_TIMEZONE", "UTC")
    assert main(["coverage", "--json"]) == 3
    assert "missing" in capsys.readouterr().err
    path = data / "oura.duckdb"
    connection = connect(path)
    create_schema(connection)
    connection.execute(
        """
        INSERT INTO daily_sleep (id, day, raw, synced_at)
        VALUES ('s', ?, '{}', ?)
        """,
        [TODAY, datetime(2024, 6, 10, tzinfo=UTC)],
    )
    connection.close()
    before = path.read_bytes()
    assert main(["coverage"]) == 0
    text = capsys.readouterr().out
    assert "daily_sleep rows=1" in text
    assert "sync_log rows=0" in text
    assert main(["coverage", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    sleep = next(item for item in payload["collections"] if item["table"] == "daily_sleep")
    assert sleep["rows"] == 1
    assert sleep["missing_days"] == []
    reported = date.fromisoformat(str(payload["today"]))
    assert sleep["freshness_days"] == (reported - TODAY).days
    assert path.read_bytes() == before
