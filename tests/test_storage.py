"""NULL stays NULL, derived ids are stable, and a missing column fails."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from tests.support import make_settings

from oura_lab.endpoints import ENDPOINTS
from oura_lab.storage import (
    SchemaError,
    StorageError,
    canonical_json,
    connect,
    create_schema,
    derive_id,
    insert_sync_log,
    prepare_data_dir,
    secure_database_files,
    upsert,
)

SYNCED_AT = datetime(2024, 5, 10, 12, tzinfo=UTC)


def _open(tmp_path: Path) -> object:
    settings = make_settings(tmp_path / "data")
    connection = connect(settings.database_path)
    create_schema(connection)
    return connection


def test_missing_values_stay_null_and_zero_stays_zero(tmp_path: Path) -> None:
    """A missing field is NULL, and a present zero is stored as zero."""
    connection = _open(tmp_path)
    endpoint = next(item for item in ENDPOINTS if item.name == "sleep")
    missing = {
        "id": "period-missing",
        "day": "2024-05-10",
        "bedtime_start": "2024-05-10T00:00:00+00:00",
        "bedtime_end": "2024-05-10T07:00:00+00:00",
        "time_in_bed": 0,
    }
    present = {
        "id": "period-zero",
        "day": "2024-05-10",
        "bedtime_start": "2024-05-10T00:00:00+00:00",
        "bedtime_end": "2024-05-10T07:00:00+00:00",
        "time_in_bed": 0,
        "low_battery_alert": False,
        "period": 0,
        "average_breath": 0,
    }
    upsert(connection, endpoint, [missing, present], SYNCED_AT)  # type: ignore[arg-type]
    rows = connection.execute(  # type: ignore[attr-defined]
        """
        SELECT id, average_breath, low_battery_alert, period, time_in_bed
        FROM sleep
        ORDER BY id
        """
    ).fetchall()
    assert rows[0] == ("period-missing", None, None, None, 0)
    assert rows[1] == ("period-zero", 0.0, False, 0, 0)
    connection.close()  # type: ignore[attr-defined]


def test_raw_matches_the_original_json(tmp_path: Path) -> None:
    """The raw column is the original record, including non-ASCII text."""
    connection = _open(tmp_path)
    endpoint = next(item for item in ENDPOINTS if item.name == "daily_sleep")
    record = {
        "id": "raw-1",
        "contributors": {"deep_sleep": 1},
        "day": "2024-05-10",
        "timestamp": "2024-05-10T08:00:00+00:00",
        "label": "café",
    }
    upsert(connection, endpoint, [record], SYNCED_AT)  # type: ignore[arg-type]
    stored = connection.execute("SELECT raw, score FROM daily_sleep").fetchone()  # type: ignore[attr-defined]
    assert stored is not None
    assert stored[0] == json.dumps(record, ensure_ascii=False)
    assert stored[0] == canonical_json(record)
    assert "café" in stored[0]
    assert "\\u00e9" not in stored[0]
    assert stored[1] is None
    connection.close()  # type: ignore[attr-defined]


def test_records_without_an_id_get_a_deterministic_id(tmp_path: Path) -> None:
    """Heart rate uses timestamp|source, and a second write updates that row."""
    connection = _open(tmp_path)
    heartrate = next(item for item in ENDPOINTS if item.name == "heartrate")
    battery = next(item for item in ENDPOINTS if item.name == "ring_battery_level")
    sample = {
        "timestamp": "2024-05-10T01:02:03+00:00",
        "timestamp_unix": 1,
        "bpm": 61,
        "source": "rest",
    }
    assert derive_id(sample) == "2024-05-10T01:02:03+00:00|rest"
    upsert(connection, heartrate, [sample], SYNCED_AT)  # type: ignore[arg-type]
    sample["bpm"] = 62
    upsert(connection, heartrate, [sample], SYNCED_AT)  # type: ignore[arg-type]
    rows = connection.execute("SELECT id, bpm FROM heartrate").fetchall()  # type: ignore[attr-defined]
    assert rows == [("2024-05-10T01:02:03+00:00|rest", 62)]
    level = {
        "timestamp": "2024-05-10T01:02:03+00:00",
        "timestamp_unix": 1,
        "level": 80,
    }
    upsert(connection, battery, [level], SYNCED_AT)  # type: ignore[arg-type]
    stored = connection.execute("SELECT id FROM ring_battery_level").fetchone()  # type: ignore[attr-defined]
    assert stored == ("2024-05-10T01:02:03+00:00",)
    connection.close()  # type: ignore[attr-defined]


def test_every_endpoint_accepts_a_minimal_row(tmp_path: Path) -> None:
    """Each collection table can store one synthetic row."""
    connection = _open(tmp_path)
    for endpoint in ENDPOINTS:
        names = {field.name for field in endpoint.fields}
        record: dict[str, object] = {}
        if "id" in names:
            record["id"] = f"id-{endpoint.name}"
        else:
            record["timestamp"] = "2024-05-10T00:00:00+00:00"
            record["timestamp_unix"] = 1
            if "source" in names:
                record["source"] = "rest"
            if "bpm" in names:
                record["bpm"] = 50
            if "level" in names:
                record["level"] = 10
        if "day" in names:
            record["day"] = "2024-05-10"
        if "start_day" in names:
            record["start_day"] = "2024-05-10"
        upsert(connection, endpoint, [record], SYNCED_AT)  # type: ignore[arg-type]
        count = connection.execute(  # type: ignore[attr-defined]
            f'SELECT COUNT(*) FROM "{endpoint.name}"'
        ).fetchone()
        assert count == (1,)
    connection.close()  # type: ignore[attr-defined]


def test_missing_column_and_invalid_type_fail(tmp_path: Path) -> None:
    """A dropped column and a bad value fail without writing a zero."""
    connection = _open(tmp_path)
    endpoint = next(item for item in ENDPOINTS if item.name == "daily_sleep")
    connection.execute("ALTER TABLE daily_sleep DROP COLUMN score")  # type: ignore[attr-defined]
    with pytest.raises(SchemaError, match="table daily_sleep is missing column score"):
        upsert(
            connection,  # type: ignore[arg-type]
            endpoint,
            [{"id": "x", "day": "2024-05-10"}],
            SYNCED_AT,
        )
    connection.execute("DROP TABLE daily_sleep")  # type: ignore[attr-defined]
    with pytest.raises(SchemaError, match="table daily_sleep does not exist"):
        upsert(connection, endpoint, [{"id": "x"}], SYNCED_AT)  # type: ignore[arg-type]
    create_schema(connection)  # type: ignore[arg-type]
    with pytest.raises(StorageError, match="field score has an invalid type"):
        upsert(
            connection,  # type: ignore[arg-type]
            endpoint,
            [{"id": "bad", "score": "nope"}],
            SYNCED_AT,
        )
    count = connection.execute("SELECT COUNT(*) FROM daily_sleep").fetchone()  # type: ignore[attr-defined]
    assert count == (0,)
    connection.close()  # type: ignore[attr-defined]


def test_invalid_records_fail_loudly() -> None:
    """Wrong types and missing identity fields raise instead of storing a zero."""
    with pytest.raises(StorageError, match="field id has an invalid type"):
        derive_id({"id": 1, "timestamp": "2024-05-10T00:00:00+00:00"})
    with pytest.raises(StorageError, match="no timestamp"):
        derive_id({"timestamp": ""})
    assert derive_id({"timestamp": "2024-05-10T00:00:00+00:00", "type": "nap"}) == (
        "2024-05-10T00:00:00+00:00|nap"
    )
    with pytest.raises(StorageError, match="not valid json"):
        canonical_json({"id": {1}})


def test_data_directory_and_wal_permissions(tmp_path: Path) -> None:
    """A blocked directory fails, and an existing WAL file is restricted."""
    blocker = tmp_path / "blocked"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(StorageError, match="data directory cannot be created"):
        prepare_data_dir(blocker / "child")
    database = tmp_path / "data" / "oura.duckdb"
    connection = connect(database)
    connection.close()
    wal = Path(str(database) + ".wal")
    wal.write_bytes(b"")
    secure_database_files(database)
    if os.name == "posix":
        assert wal.stat().st_mode & 0o777 == 0o600


def test_field_type_errors(tmp_path: Path) -> None:
    """Present values with the wrong JSON type are rejected."""
    connection = _open(tmp_path)
    sleep = next(item for item in ENDPOINTS if item.name == "sleep")
    daily = next(item for item in ENDPOINTS if item.name == "daily_sleep")
    cases = [
        (sleep, {"id": "t", "day": "2024-05-10", "type": 1}, "field type"),
        (sleep, {"id": "p", "day": "2024-05-10", "period": True}, "field period"),
        (sleep, {"id": "b", "day": "2024-05-10", "average_breath": "x"}, "field average_breath"),
        (
            sleep,
            {"id": "f", "day": "2024-05-10", "low_battery_alert": 0},
            "field low_battery_alert",
        ),
        (daily, {"id": "d", "day": 1}, "field day"),
        (daily, {"id": "e", "day": "not-a-date"}, "invalid date"),
        (daily, {"id": "j", "contributors": {1}}, "field contributors"),
    ]
    for endpoint, record, match in cases:
        with pytest.raises(StorageError, match=match):
            upsert(connection, endpoint, [record], SYNCED_AT)  # type: ignore[arg-type]
    connection.close()  # type: ignore[attr-defined]


def test_database_permissions(tmp_path: Path) -> None:
    """The data directory is 0700 and the database file is 0600 on POSIX."""
    settings = make_settings(tmp_path / "data")
    connection = connect(settings.database_path)
    create_schema(connection)
    insert_sync_log(
        connection,
        run_at=SYNCED_AT,
        endpoint="_run",
        rows=0,
        status="start",
        detail=None,
    )
    connection.close()
    if os.name != "posix":
        return
    assert settings.data_dir.stat().st_mode & 0o777 == 0o700
    assert settings.database_path.stat().st_mode & 0o777 == 0o600
    wal = Path(str(settings.database_path) + ".wal")
    if wal.exists():
        assert wal.stat().st_mode & 0o777 == 0o600
