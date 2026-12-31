"""Chunking, overlap, pagination, skip, and a secret-free log."""

from __future__ import annotations

import json
import logging
import urllib.parse
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import pytest
from tests.support import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
    FakeAPI,
    clock_at,
    json_bytes,
    make_settings,
    noon_utc,
    write_tokens,
)

from oura_lab.config import Settings
from oura_lab.endpoints import ENDPOINTS, OPENAPI_DOCUMENT_VERSION
from oura_lab.http import HttpRequest, HttpResponse
from oura_lab.storage import StorageError
from oura_lab.sync import SyncMode, iter_date_chunks, run_sync


def _prepare(
    tmp_path: Path,
    *,
    expires_at: int = 9_999_999_999,
    overlap_days: int = 3,
    include_personal_info: bool = False,
    timezone: ZoneInfo | None = None,
) -> Settings:
    data = tmp_path / "data"
    data.mkdir()
    write_tokens(data / "tokens.json", expires_at=expires_at)
    return make_settings(
        data,
        overlap_days=overlap_days,
        include_personal_info=include_personal_info,
        timezone=timezone,
    )


def _run(
    settings: Settings,
    api: FakeAPI,
    *,
    mode: SyncMode = "incremental",
    clock: Callable[[], float] | None = None,
) -> None:
    run_sync(
        settings,
        mode=mode,
        transport=api.transport,
        sleep=api.sleep,
        clock=noon_utc() if clock is None else clock,
    )


def _rows(database: Path, sql: str) -> list[tuple[object, ...]]:
    connection = duckdb.connect(str(database))
    try:
        return list(connection.execute(sql).fetchall())
    finally:
        connection.close()


def test_openapi_document_is_pinned() -> None:
    """The registry records the OpenAPI document revision it was read from."""
    assert OPENAPI_DOCUMENT_VERSION == "1.43"


def test_date_chunks_cover_leap_day_and_the_new_year() -> None:
    """90 and 30 day windows are exclusive, contiguous, and include leap day."""
    leap = iter_date_chunks(date(2020, 2, 1), date(2020, 4, 30), 90)
    assert leap == [(date(2020, 2, 1), date(2020, 5, 1))]
    assert leap[0][0] <= date(2020, 2, 29) < leap[0][1]
    longer = iter_date_chunks(date(2020, 2, 1), date(2020, 5, 1), 90)
    assert longer == [
        (date(2020, 2, 1), date(2020, 5, 1)),
        (date(2020, 5, 1), date(2020, 5, 2)),
    ]
    february = iter_date_chunks(date(2024, 2, 1), date(2024, 3, 1), 30)
    assert february == [(date(2024, 2, 1), date(2024, 3, 2))]
    assert february[0][0] <= date(2024, 2, 29) < february[0][1]
    past_leap = iter_date_chunks(date(2024, 2, 1), date(2024, 3, 2), 30)
    assert past_leap == [
        (date(2024, 2, 1), date(2024, 3, 2)),
        (date(2024, 3, 2), date(2024, 3, 3)),
    ]
    new_year = iter_date_chunks(date(2023, 11, 1), date(2024, 1, 29), 90)
    assert new_year == [(date(2023, 11, 1), date(2024, 1, 30))]
    assert new_year[0][0] <= date(2023, 12, 31) < new_year[0][1]
    assert new_year[0][0] <= date(2024, 1, 1) < new_year[0][1]
    crossed = iter_date_chunks(date(2023, 11, 1), date(2024, 3, 1), 90)
    assert crossed == [
        (date(2023, 11, 1), date(2024, 1, 30)),
        (date(2024, 1, 30), date(2024, 3, 2)),
    ]
    assert crossed[0][1] == crossed[1][0]
    assert iter_date_chunks(date(2024, 5, 2), date(2024, 5, 1), 90) == []
    with pytest.raises(ValueError, match="max_days"):
        iter_date_chunks(date(2024, 5, 1), date(2024, 5, 2), 0)


def test_incremental_window_and_upsert(tmp_path: Path) -> None:
    """An incremental run covers today plus the previous N days and updates the same id."""
    settings = _prepare(tmp_path)
    scores = iter([10, 80])

    def handler(request: HttpRequest) -> HttpResponse | None:
        if not request.url.split("?", 1)[0].endswith("/daily_sleep"):
            return None
        record = {
            "id": "sleep-1",
            "day": "2024-05-10",
            "timestamp": "2024-05-10T00:00:00+00:00",
            "score": next(scores),
        }
        return HttpResponse(200, json_bytes({"data": [record], "next_token": None}), {})

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    queries = [api.query(request) for request in api.by_path("/daily_sleep")]
    assert queries == [{"start_date": "2024-05-07", "end_date": "2024-05-11"}]
    heart = [api.query(request) for request in api.by_path("/heartrate")]
    assert heart[0]["start_datetime"] == "2024-02-11T00:00:00+00:00"
    assert heart[-1]["end_datetime"] == "2024-05-11T00:00:00+00:00"
    _run(settings, api)
    rows = _rows(settings.database_path, "SELECT id, score FROM daily_sleep")
    assert rows == [("sleep-1", 80)]


def test_datetime_window_uses_the_configured_timezone(tmp_path: Path) -> None:
    """Heart rate bounds are midnights in the configured timezone."""
    settings = _prepare(tmp_path, timezone=ZoneInfo("Asia/Tokyo"))
    api = FakeAPI()
    moment = datetime(2024, 5, 10, 16, tzinfo=UTC)
    _run(settings, api, clock=clock_at(moment))
    heart = [api.query(request) for request in api.by_path("/heartrate")]
    assert heart[0]["start_datetime"] == "2024-02-12T00:00:00+09:00"
    assert heart[-1]["end_datetime"] == "2024-05-12T00:00:00+09:00"


def test_raw_round_trip_and_missing_values(tmp_path: Path) -> None:
    """raw matches the parsed record, and a missing score stays NULL."""
    settings = _prepare(tmp_path)
    record = {
        "id": "raw-1",
        "contributors": {"deep_sleep": 1},
        "day": "2024-05-10",
        "timestamp": "2024-05-10T08:00:00+00:00",
        "label": "café",
    }
    zero = {
        "id": "raw-0",
        "day": "2024-05-09",
        "timestamp": "2024-05-09T08:00:00+00:00",
        "score": 0,
    }

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.split("?", 1)[0].endswith("/daily_sleep"):
            return HttpResponse(200, json_bytes({"data": [record, zero], "next_token": None}), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    rows = _rows(
        settings.database_path,
        "SELECT id, score, raw FROM daily_sleep ORDER BY id",
    )
    assert rows[0][0] == "raw-0"
    assert rows[0][1] == 0
    assert rows[1] == ("raw-1", None, json.dumps(record, ensure_ascii=False))
    assert "café" in str(rows[1][2])
    assert "\\u00e9" not in str(rows[1][2])


def test_pagination_shapes(tmp_path: Path) -> None:
    """A data document, a bare list, and a single object are all stored."""
    settings = _prepare(tmp_path, include_personal_info=True)
    pages = {
        None: {"data": [{"id": "a", "day": "2024-05-08"}], "next_token": "p1"},
        "p1": {"data": [{"id": "b", "day": "2024-05-09"}], "next_token": "p2"},
        "p2": {"data": [{"id": "c", "day": "2024-05-10"}], "next_token": None},
    }

    def handler(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/daily_sleep"):
            parsed = urllib.parse.parse_qs(urllib.parse.urlsplit(request.url).query)
            values = parsed.get("next_token")
            token = values[0] if values else None
            return HttpResponse(200, json_bytes(pages[token]), {})
        if path.endswith("/heartrate"):
            sample = {
                "timestamp": "2024-05-10T01:02:03+00:00",
                "timestamp_unix": 1,
                "bpm": 55,
                "source": "awake",
            }
            return HttpResponse(200, json_bytes([sample]), {})
        if path.endswith("/personal_info"):
            return HttpResponse(200, json_bytes({"id": "person-1"}), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    stored_ids = _rows(settings.database_path, "SELECT id FROM daily_sleep ORDER BY id")
    ids = [row[0] for row in stored_ids]
    assert ids == ["a", "b", "c"]
    tokens = [api.query(request).get("next_token") for request in api.by_path("/daily_sleep")]
    assert tokens == [None, "p1", "p2"]
    heart = _rows(settings.database_path, "SELECT id FROM heartrate")
    assert heart == [("2024-05-10T01:02:03+00:00|awake",)]
    person = _rows(settings.database_path, "SELECT id FROM personal_info")
    assert person == [("person-1",)]


def test_personal_info_is_not_requested_unless_enabled(tmp_path: Path) -> None:
    """The default run does not call personal_info."""
    settings = _prepare(tmp_path)
    api = FakeAPI()
    _run(settings, api)
    assert api.by_path("/personal_info") == []
    status = _rows(
        settings.database_path,
        "SELECT status FROM sync_log WHERE endpoint = 'personal_info'",
    )
    assert status == [("disabled",)]


def test_skip_partial_and_vo2_alias(tmp_path: Path) -> None:
    """First-page denials skip, a later failure is partial, and vo2 sticks."""
    settings = _prepare(tmp_path, overlap_days=91)
    state = {"vo2": 0, "sleep_pages": 0}

    def handler(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/daily_sleep"):
            state["sleep_pages"] += 1
            if "next_token=" not in request.url:
                record = {"id": "s1", "day": "2024-02-09", "score": 1}
                return HttpResponse(200, json_bytes({"data": [record], "next_token": "more"}), {})
            return HttpResponse(500, b"unavailable", {})
        if path.endswith("/sleep"):
            return HttpResponse(403, b"forbidden", {})
        if path.endswith("/daily_readiness"):
            return HttpResponse(400, b"bad", {})
        if path.endswith("/vO2_max"):
            state["vo2"] += 1
            return HttpResponse(404, b"missing", {})
        if path.endswith("/vo2_max"):
            query = api.query(request)
            if query.get("start_date") == "2024-02-11" and "next_token=" not in request.url:
                record = {
                    "id": "v1",
                    "day": "2024-02-11",
                    "timestamp": "2024-02-12T00:00:00+00:00",
                    "vo2_max": 41,
                }
                return HttpResponse(200, json_bytes({"data": [record], "next_token": "more"}), {})
            return HttpResponse(404, b"later missing", {})
        if path.endswith("/daily_activity"):
            return HttpResponse(404, b"no activity", {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    log = {
        row[0]: row[1]
        for row in _rows(settings.database_path, "SELECT endpoint, status FROM sync_log")
    }
    assert log["daily_sleep"] == "partial"
    assert log["sleep"] == "skip_403"
    assert log["daily_readiness"] == "error_400"
    assert log["daily_activity"] == "skip_404"
    assert log["vo2_max"] == "partial"
    assert state["vo2"] == 1
    assert api.by_path("/daily_spo2")
    stored = _rows(settings.database_path, "SELECT id FROM daily_sleep")
    assert stored == [("s1",)]
    vo2_paths = [
        request.url.split("?", 1)[0]
        for request in api.requests
        if "O2_max" in request.url or request.url.split("?", 1)[0].endswith("/vo2_max")
    ]
    assert vo2_paths[0].endswith("/vO2_max")
    assert all(path.endswith("/vo2_max") for path in vo2_paths[1:])


def test_chunk_failure_continues(tmp_path: Path) -> None:
    """A failed middle chunk does not stop the next chunk."""
    settings = _prepare(tmp_path, overlap_days=200)

    def handler(request: HttpRequest) -> HttpResponse | None:
        if not request.url.split("?", 1)[0].endswith("/daily_sleep"):
            return None
        start = api.query(request).get("start_date")
        if start == "2023-10-23":
            record = {"id": "early", "day": "2023-10-23", "score": 3}
            return HttpResponse(200, json_bytes({"data": [record], "next_token": None}), {})
        if start == "2024-01-21":
            return HttpResponse(400, b"bad chunk", {})
        if start == "2024-04-20":
            return HttpResponse(200, b'{"data":[],"next_token":null}', {})
        return HttpResponse(200, b'{"data":[],"next_token":null}', {})

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    starts = [api.query(request).get("start_date") for request in api.by_path("/daily_sleep")]
    assert starts == ["2023-10-23", "2024-01-21", "2024-04-20"]
    ends = [api.query(request).get("end_date") for request in api.by_path("/daily_sleep")]
    assert ends == ["2024-01-21", "2024-04-20", "2024-05-11"]
    status = _rows(
        settings.database_path,
        "SELECT status, rows FROM sync_log WHERE endpoint = 'daily_sleep'",
    )
    assert status == [("partial", 1)]


def test_backfill_uses_the_earliest_stored_day(tmp_path: Path) -> None:
    """Datetime backfill starts at the earliest daily day when one exists."""
    settings = _prepare(tmp_path)

    def handler(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/daily_sleep") and "start_date=2018-01-01" in request.url:
            record = {"id": "old", "day": "2021-07-04", "score": 1}
            return HttpResponse(200, json_bytes({"data": [record], "next_token": None}), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api, mode="backfill")
    heart = api.by_path("/heartrate")
    assert api.query(heart[0])["start_datetime"].startswith("2024-02-11T00:00:00")
    sleep = api.by_path("/daily_sleep")
    assert api.query(sleep[0])["start_date"] == "2018-01-01"


def test_backfill_without_daily_rows_starts_in_2018(tmp_path: Path) -> None:
    """With no daily rows, heart rate backfill stays inside the 90 day hub window."""
    settings = _prepare(tmp_path)
    api = FakeAPI()
    _run(settings, api, mode="backfill")
    heart = api.by_path("/heartrate")
    assert api.query(heart[0])["start_datetime"].startswith("2024-02-11T00:00:00")


def test_logs_do_not_contain_secrets(tmp_path: Path) -> None:
    """A full run log does not contain the secret, the client id, or a token."""
    settings = _prepare(tmp_path, expires_at=1)
    secret_body = json_bytes({"detail": CLIENT_SECRET, "client": CLIENT_ID, "token": ACCESS_TOKEN})

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            payload = {
                "access_token": "synthetic-access-token-next",
                "refresh_token": "synthetic-refresh-token-next",
                "expires_in": 3600,
                "token_type": "Bearer",
            }
            return HttpResponse(200, json_bytes(payload), {})
        if request.url.split("?", 1)[0].endswith("/daily_sleep"):
            return HttpResponse(400, secret_body, {})
        return None

    api = FakeAPI()
    api.add(handler)
    buffer = _Buffer()
    stream = logging.StreamHandler(buffer)
    logger = logging.getLogger("oura_lab")
    previous = logger.level
    logger.setLevel(logging.DEBUG)
    logger.addHandler(stream)
    try:
        _run(settings, api)
    finally:
        logger.removeHandler(stream)
        logger.setLevel(previous)
    text = buffer.getvalue()
    for secret in (
        CLIENT_SECRET,
        CLIENT_ID,
        ACCESS_TOKEN,
        REFRESH_TOKEN,
        "synthetic-access-token-next",
        "synthetic-refresh-token-next",
    ):
        assert secret not in text
    assert "api.ouraring.com" not in text
    assert "oauth/token" not in text
    details = _rows(settings.database_path, "SELECT COALESCE(detail, '') FROM sync_log")
    blob = " ".join(str(row[0]) for row in details)
    assert CLIENT_SECRET not in blob
    assert ACCESS_TOKEN not in blob
    runs = _rows(
        settings.database_path,
        "SELECT status FROM sync_log WHERE endpoint = '_run'",
    )
    assert ("start",) in runs
    assert ("done",) in runs


def test_bad_payloads_are_recorded_and_a_bad_row_stops_the_run(tmp_path: Path) -> None:
    """Unusable pages are errors, and a mistyped field aborts the run."""
    settings = _prepare(tmp_path)

    def bad_page(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/daily_sleep"):
            return HttpResponse(200, b"not-json", {})
        if path.endswith("/sleep"):
            return HttpResponse(200, json_bytes({"data": {"id": "x"}, "next_token": None}), {})
        if path.endswith("/daily_readiness"):
            return HttpResponse(200, json_bytes([1]), {})
        if path.endswith("/daily_activity"):
            return HttpResponse(200, json_bytes({"next_token": 1, "data": []}), {})
        if path.endswith("/workout"):
            return HttpResponse(200, b"{}", {})
        if path.endswith("/heartrate"):
            return HttpResponse(
                200,
                json_bytes(
                    {
                        "data": [
                            {
                                "timestamp": "2024-05-10T00:00:00+00:00",
                                "source": "rest",
                                "bpm": 1,
                                "timestamp_unix": 1,
                            }
                        ],
                        "next_token": "again",
                    }
                ),
                {},
            )
        return None

    api = FakeAPI()
    api.add(bad_page)
    _run(settings, api)
    log = {
        row[0]: row[1]
        for row in _rows(settings.database_path, "SELECT endpoint, status FROM sync_log")
    }
    assert log["daily_sleep"] == "error_parse"
    assert log["sleep"] == "error_parse"
    assert log["daily_readiness"] == "error_parse"
    assert log["daily_activity"] == "error_parse"
    assert log["workout"] == "error_parse"
    assert log["heartrate"] == "partial"

    def bad_row(request: HttpRequest) -> HttpResponse | None:
        if request.url.split("?", 1)[0].endswith("/daily_sleep"):
            return HttpResponse(200, json_bytes({"data": [{"id": "x", "score": "nope"}]}), {})
        return None

    broken = FakeAPI()
    broken.add(bad_row)
    with pytest.raises(StorageError, match="field score"):
        _run(settings, broken)
    runs = _rows(
        settings.database_path,
        "SELECT status FROM sync_log WHERE endpoint = '_run' AND status = 'error'",
    )
    assert runs


def test_future_daily_row_skips_datetime_backfill(tmp_path: Path) -> None:
    """A daily day after today produces no datetime requests for that window."""
    settings = _prepare(tmp_path)

    def handler(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/daily_sleep") and "start_date=2018-01-01" in request.url:
            record = {"id": "future", "day": "2099-01-01", "score": 1}
            return HttpResponse(200, json_bytes({"data": [record], "next_token": None}), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api, mode="backfill")
    heart = api.by_path("/heartrate")
    assert heart
    assert api.query(heart[0])["start_datetime"].startswith("2024-02-11T00:00:00")


def test_registry_matches_the_brief() -> None:
    """Names, kinds, the vo2 alias, and the personal_info opt-in match the spec."""
    by_name = {endpoint.name: endpoint for endpoint in ENDPOINTS}
    assert len(by_name) == len(ENDPOINTS)
    date_names = {
        "daily_sleep",
        "sleep",
        "daily_readiness",
        "daily_activity",
        "daily_spo2",
        "daily_stress",
        "daily_resilience",
        "daily_cardiovascular_age",
        "vo2_max",
        "workout",
        "session",
        "enhanced_tag",
        "tag",
        "sleep_time",
        "rest_mode_period",
    }
    assert {name for name, item in by_name.items() if item.kind == "date"} == date_names
    assert {name for name, item in by_name.items() if item.kind == "datetime"} == {
        "heartrate",
        "ring_battery_level",
    }
    assert {name for name, item in by_name.items() if item.kind == "none"} == {
        "ring_configuration",
        "personal_info",
    }
    assert by_name["vo2_max"].path == "/v2/usercollection/vO2_max"
    assert by_name["vo2_max"].alias_path == "/v2/usercollection/vo2_max"
    assert by_name["personal_info"].opt_in is True
    assert sum(1 for item in ENDPOINTS if item.opt_in) == 1
    assert by_name["enhanced_tag"].date_column() == "start_day"
    assert by_name["heartrate"].date_column() is None
    for endpoint in ENDPOINTS:
        if endpoint.name != "vo2_max":
            assert endpoint.path == f"/v2/usercollection/{endpoint.name}"
        assert endpoint.fields


def test_a_declined_workout_scope_still_syncs_the_rest(tmp_path: Path) -> None:
    """A 403 on workout skips that collection and keeps the other pulls."""
    settings = _prepare(tmp_path)

    def handler(request: HttpRequest) -> HttpResponse | None:
        path = request.url.split("?", 1)[0]
        if path.endswith("/workout"):
            return HttpResponse(403, b"forbidden", {})
        if path.endswith("/daily_sleep"):
            record = {"id": "sleep-1", "day": "2024-05-10", "score": 1}
            return HttpResponse(200, json_bytes({"data": [record], "next_token": None}), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    log = {
        row[0]: row[1]
        for row in _rows(settings.database_path, "SELECT endpoint, status FROM sync_log")
    }
    assert log["workout"] == "skip_403"
    assert log["daily_sleep"] == "ok"
    assert _rows(settings.database_path, "SELECT id FROM daily_sleep") == [("sleep-1",)]


def test_personal_info_sync_drops_identifiers(tmp_path: Path) -> None:
    """When personal_info is enabled, only id and weight are stored."""
    settings = _prepare(tmp_path, include_personal_info=True)

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.split("?", 1)[0].endswith("/personal_info"):
            body = {
                "id": "person-1",
                "age": 40,
                "weight": 71.2,
                "height": 1.7,
                "biological_sex": "dropped",
                "email": "dropped",
            }
            return HttpResponse(200, json_bytes(body), {})
        return None

    api = FakeAPI()
    api.add(handler)
    _run(settings, api)
    row = _rows(
        settings.database_path,
        "SELECT weight, age, height, biological_sex, email, raw FROM personal_info",
    )
    assert row[0][0] == 71.2
    assert row[0][1:5] == (None, None, None, None)
    assert json.loads(str(row[0][5])) == {"id": "person-1", "weight": 71.2}


class _Buffer:
    """A small text buffer with the stream methods a log handler uses."""

    def __init__(self) -> None:
        self._parts: list[str] = []

    def write(self, text: str) -> int:
        self._parts.append(text)
        return len(text)

    def flush(self) -> None:
        return None

    def getvalue(self) -> str:
        return "".join(self._parts)
