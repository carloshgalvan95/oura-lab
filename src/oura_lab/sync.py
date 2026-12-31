"""Chunked pulls of Oura API v2 collections.

Date collections use windows of at most 90 days. Heart rate style collections
use windows of at most 30 days. The documented rate limit is 5000 requests per
5 minutes. These windows keep the request count under that limit, so there is
no separate limiter.

``end_date`` is exclusive: it is the day after the last wanted day. Datetime
windows use the same exclusive boundary, formatted as midnight in the
configured timezone. The OpenAPI document does not say whether ``end_datetime``
is exclusive.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal, cast
from zoneinfo import ZoneInfo

import duckdb

from oura_lab.auth import (
    AccessTokenProvider,
    AuthorizedClient,
    TokenRefresher,
    TokenStorage,
    TokenStore,
)
from oura_lab.config import Settings
from oura_lab.endpoints import ENDPOINTS, Endpoint
from oura_lab.http import HttpClient, RetryError, Transport
from oura_lab.storage import (
    connect,
    create_schema,
    insert_sync_log,
    min_date,
    prepare_data_dir,
    secure_database_files,
    upsert,
)

logger = logging.getLogger("oura_lab.sync")

DATE_CHUNK_DAYS = 90
DATETIME_CHUNK_DAYS = 30
BACKFILL_START = date(2018, 1, 1)
HUB_BACKFILL_DAYS = 90
# ADR 0022: newly granted collections stay inside 90 days so one Lambda run stays
# under the 5 minute timeout. The original daily collections keep the 2018 start.
BOUNDED_ENDPOINTS = frozenset(
    {
        "heartrate",
        "workout",
        "session",
        "daily_spo2",
        "daily_cardiovascular_age",
        "vo2_max",
        "enhanced_tag",
        "tag",
        "ring_battery_level",
        "ring_configuration",
    }
)
SyncMode = Literal["incremental", "backfill"]


class ParseProblem(Exception):
    """Raised when a response is not one of the supported shapes."""


@dataclass(frozen=True)
class EndpointResult:
    """The outcome of one collection during a run."""

    rows: int
    status: str
    detail: str | None


@dataclass(frozen=True)
class _PageFailure:
    code: str
    detail: str


def iter_date_chunks(start: date, end: date, max_days: int) -> list[tuple[date, date]]:
    """Split an inclusive date range into exclusive-end chunks.

    Args:
        start: The first day to include.
        end: The last day to include.
        max_days: The maximum number of days in one chunk.

    Returns:
        Pairs of ``(start_inclusive, end_exclusive)``. The next chunk starts
        where the previous one ends. An empty list means ``end`` is before
        ``start``.

    Raises:
        ValueError: When ``max_days`` is below 1.
    """
    if max_days < 1:
        raise ValueError("max_days must be positive")
    if end < start:
        return []
    chunks: list[tuple[date, date]] = []
    window = start
    while window <= end:
        last = window + timedelta(days=max_days - 1)
        if last > end:
            last = end
        end_exclusive = last + timedelta(days=1)
        chunks.append((window, end_exclusive))
        window = end_exclusive
    return chunks


def run_sync(
    settings: Settings,
    *,
    mode: SyncMode,
    transport: Transport | None = None,
    sleep: Callable[[float], None] | None = None,
    clock: Callable[[], float] | None = None,
    token_store: TokenStorage | None = None,
) -> None:
    """Pull every enabled collection into the local database.

    Args:
        settings: Environment settings.
        mode: ``incremental`` pulls the overlap window. ``backfill`` starts at
            2018-01-01.
        transport: Optional HTTP transport. The default uses urllib.
        sleep: Optional sleep function used between retries.
        clock: Optional clock returning a Unix timestamp.
        token_store: Optional place to load and save the token pair. The
            default is the token file in the data directory.

    Raises:
        AuthError: When the token file or a refresh fails.
        StorageError: When the database schema or a record is invalid.
    """
    clock_fn = time.time if clock is None else clock
    prepare_data_dir(settings.data_dir)
    _pull_all(
        settings,
        mode=mode,
        transport=transport,
        sleep=sleep,
        clock=clock_fn,
        token_store=token_store,
    )


def _pull_all(
    settings: Settings,
    *,
    mode: SyncMode,
    transport: Transport | None,
    sleep: Callable[[float], None] | None,
    clock: Callable[[], float],
    token_store: TokenStorage | None,
) -> None:
    http = HttpClient(
        user_agent=settings.user_agent,
        transport=transport,
        sleep=sleep,
        clock=clock,
    )
    store: TokenStorage = TokenStore(settings.token_path) if token_store is None else token_store
    store.load()
    refresher = TokenRefresher(
        store,
        http,
        client_id=settings.client_id,
        client_secret=settings.client_secret,
        token_url=settings.token_url,
        clock=clock,
    )
    provider = AccessTokenProvider(store, refresher, clock=clock)
    client = AuthorizedClient(http, provider)
    now = int(clock())
    today = datetime.fromtimestamp(now, settings.timezone).date()
    run_at = datetime.fromtimestamp(now, UTC)
    if mode == "incremental":
        # Today plus the previous N days. N is 3 by default, so 4 calendar days.
        window_start = today - timedelta(days=settings.overlap_days)
    else:
        window_start = BACKFILL_START
    connection = connect(settings.database_path)
    total = 0
    try:
        create_schema(connection)
        insert_sync_log(
            connection,
            run_at=run_at,
            endpoint="_run",
            rows=0,
            status="start",
            detail=None,
        )
        try:
            for endpoint in ENDPOINTS:
                result = _pull_endpoint(
                    connection,
                    client,
                    endpoint,
                    settings,
                    mode=mode,
                    window_start=window_start,
                    today=today,
                    synced_at=run_at,
                )
                total += result.rows
                insert_sync_log(
                    connection,
                    run_at=run_at,
                    endpoint=endpoint.name,
                    rows=result.rows,
                    status=result.status,
                    detail=result.detail,
                )
                logger.info(
                    "endpoint %s status %s rows %s",
                    endpoint.name,
                    result.status,
                    result.rows,
                )
            insert_sync_log(
                connection,
                run_at=run_at,
                endpoint="_run",
                rows=total,
                status="done",
                detail=None,
            )
        except Exception:
            _record_run_error(connection, run_at, total)
            raise
    finally:
        connection.close()
        secure_database_files(settings.database_path)


def _record_run_error(
    connection: duckdb.DuckDBPyConnection,
    run_at: datetime,
    total: int,
) -> None:
    try:
        insert_sync_log(
            connection,
            run_at=run_at,
            endpoint="_run",
            rows=total,
            status="error",
            detail=None,
        )
    except Exception:
        logger.info("could not record the run error")


def _pull_endpoint(
    connection: duckdb.DuckDBPyConnection,
    client: AuthorizedClient,
    endpoint: Endpoint,
    settings: Settings,
    *,
    mode: SyncMode,
    window_start: date,
    today: date,
    synced_at: datetime,
) -> EndpointResult:
    if endpoint.opt_in and not settings.include_personal_info:
        return EndpointResult(rows=0, status="disabled", detail=None)
    start = window_start
    if endpoint.name in BOUNDED_ENDPOINTS:
        start = _bounded_start(connection, endpoint, today, mode, window_start)
    elif endpoint.kind == "datetime" and mode == "backfill":
        earliest = _earliest_stored_day(connection)
        if earliest is not None:
            start = earliest
    windows: Sequence[tuple[date, date] | None]
    if endpoint.kind == "none":
        windows = [None]
    else:
        max_days = DATE_CHUNK_DAYS if endpoint.kind == "date" else DATETIME_CHUNK_DAYS
        windows = iter_date_chunks(start, today, max_days)
        if not windows:
            return EndpointResult(rows=0, status="ok", detail=None)
    return _pull_chunks(
        connection,
        client,
        endpoint,
        settings,
        chunks=windows,
        synced_at=synced_at,
    )


def _pull_chunks(
    connection: duckdb.DuckDBPyConnection,
    client: AuthorizedClient,
    endpoint: Endpoint,
    settings: Settings,
    *,
    chunks: Sequence[tuple[date, date] | None],
    synced_at: datetime,
) -> EndpointResult:
    path = endpoint.path
    alias_tried = False
    first_page = True
    rows = 0
    failures: list[_PageFailure] = []
    base = settings.api_base_url.rstrip("/")
    for chunk in chunks:
        params = _chunk_params(endpoint, chunk, settings.timezone)
        page_token: str | None = None
        seen: set[str] = set()
        while True:
            query = dict(params)
            if page_token is not None:
                query["next_token"] = page_token
            try:
                result = client.get(base + path, query)
            except RetryError as exc:
                code = "network" if exc.status is None else str(exc.status)
                detail = "network error" if exc.status is None else f"status {exc.status}"
                failures.append(_PageFailure(code, detail))
                first_page = False
                break
            if (
                result.status == 404
                and endpoint.alias_path is not None
                and not alias_tried
                and first_page
                and page_token is None
            ):
                alias_tried = True
                path = endpoint.alias_path
                continue
            if first_page and result.status in {401, 403, 404}:
                return EndpointResult(rows=0, status=f"skip_{result.status}", detail=None)
            first_page = False
            if result.error is not None or result.status != 200:
                failures.append(_PageFailure(str(result.status), f"status {result.status}"))
                break
            try:
                payload = _decode_json(result.body)
                records, token = parse_collection(payload)
            except ParseProblem as exc:
                failures.append(_PageFailure("parse", str(exc)))
                break
            rows += upsert(connection, endpoint, records, synced_at)
            if token is None:
                break
            if token in seen:
                failures.append(_PageFailure("parse", "repeated next_token"))
                break
            seen.add(token)
            page_token = token
    return _finish(rows, failures)


def parse_collection(payload: object) -> tuple[list[dict[str, object]], str | None]:
    """Split a response into records and an optional next token.

    Args:
        payload: A decoded JSON value. Accepted shapes are a document with
            ``data`` and ``next_token``, a bare list, or one object with ``id``.

    Returns:
        The records and the next token, or None when there is no further page.

    Raises:
        ParseProblem: When the shape is not one of the three supported ones.
    """
    if isinstance(payload, list):
        return [_as_record(item) for item in payload], None
    if isinstance(payload, dict):
        if "data" in payload:
            data = payload["data"]
            if not isinstance(data, list):
                raise ParseProblem("response shape was not recognized")
            token = payload.get("next_token")
            if token is None or token == "":
                next_token = None
            elif isinstance(token, str):
                next_token = token
            else:
                raise ParseProblem("response shape was not recognized")
            return [_as_record(item) for item in data], next_token
        if "id" in payload:
            return [_as_record_dict(payload)], None
    raise ParseProblem("response shape was not recognized")


def _finish(rows: int, failures: list[_PageFailure]) -> EndpointResult:
    if not failures:
        return EndpointResult(rows=rows, status="ok", detail=None)
    detail = "; ".join(item.detail for item in failures)
    if len(detail) > 500:
        detail = detail[:500]
    if rows > 0:
        return EndpointResult(rows=rows, status="partial", detail=detail)
    return EndpointResult(rows=rows, status=f"error_{failures[0].code}", detail=detail)


def _chunk_params(
    endpoint: Endpoint,
    chunk: tuple[date, date] | None,
    timezone: ZoneInfo,
) -> dict[str, str]:
    if chunk is None or endpoint.kind == "none":
        return {}
    start, end_exclusive = chunk
    if endpoint.kind == "datetime":
        return {
            "start_datetime": _midnight(start, timezone),
            "end_datetime": _midnight(end_exclusive, timezone),
        }
    return {
        "start_date": start.isoformat(),
        "end_date": end_exclusive.isoformat(),
    }


def _midnight(day: date, timezone: ZoneInfo) -> str:
    return datetime(day.year, day.month, day.day, tzinfo=timezone).isoformat()


def _bounded_start(
    connection: duckdb.DuckDBPyConnection,
    endpoint: Endpoint,
    today: date,
    mode: SyncMode,
    window_start: date,
) -> date:
    """Return the first day a newly granted collection should pull.

    An empty table, or a table whose earliest day is still inside the 90 day
    window but short of it, starts at today minus 89 days. Once that window is
    filled, incremental mode uses the overlap window.
    """
    target = today - timedelta(days=HUB_BACKFILL_DAYS - 1)
    earliest = _endpoint_earliest_day(connection, endpoint)
    if earliest is None or earliest > target:
        return target
    if mode == "incremental":
        return window_start
    return target


def _endpoint_earliest_day(
    connection: duckdb.DuckDBPyConnection, endpoint: Endpoint
) -> date | None:
    column = endpoint.date_column()
    if column is not None:
        return min_date(connection, endpoint.name, column)
    if endpoint.kind != "datetime":
        return None
    if "timestamp" not in {item.name for item in endpoint.fields}:
        return None
    row = connection.execute(f'SELECT MIN("timestamp") FROM "{endpoint.name}"').fetchone()
    if row is None or row[0] is None:
        return None
    value = row[0]
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None


def _earliest_stored_day(connection: duckdb.DuckDBPyConnection) -> date | None:
    found: list[date] = []
    for endpoint in ENDPOINTS:
        if endpoint.kind != "date":
            continue
        column = endpoint.date_column()
        if column is None:
            continue
        value = min_date(connection, endpoint.name, column)
        if value is not None:
            found.append(value)
    if not found:
        return None
    return min(found)


def _decode_json(body: bytes) -> object:
    try:
        return cast(object, json.loads(body))
    except json.JSONDecodeError:
        raise ParseProblem("response was not valid json") from None


def _as_record(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ParseProblem("response shape was not recognized")
    return _as_record_dict(value)


def _as_record_dict(value: Mapping[object, object]) -> dict[str, object]:
    record: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise ParseProblem("response shape was not recognized")
        record[key] = item
    return record
