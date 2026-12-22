"""The sync job: lease, skips, token write order, lost refresh, and the warehouse."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pytest
from tests.backend.backend_support import USER_A, USER_B, World
from tests.support import FakeAPI

from oura_lab.auth import TokenSet
from oura_lab.backend import keys, sync_job
from oura_lab.backend.ports import UserRecord
from oura_lab.backend.sync_job import FixtureSnapshotBuilder, SyncDeps, handler
from oura_lab.config import Settings
from oura_lab.http import HttpRequest, HttpResponse, NetworkError

TOKEN_PATH = "/oauth/token"


def _is_token_request(request: HttpRequest) -> bool:
    return request.url.split("?", 1)[0].endswith(TOKEN_PATH)


def _new_pair() -> HttpResponse:
    body = {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 3600}
    return HttpResponse(200, json.dumps(body).encode(), {})


def _setup() -> tuple[World, FakeAPI, SyncDeps]:
    world = World()
    world.seed_user(USER_A, warehouse=False)
    world.table.release_lease(USER_A, "owner")
    api = FakeAPI()
    return world, api, world.sync(api.transport, api.sleep)


def _expire(world: World) -> None:
    world.vault.write(USER_A, TokenSet("old-access", "old-refresh", int(world.clock.now()) - 10))
    world.vault.writes.clear()


def _data_requests(api: FakeAPI) -> list[HttpRequest]:
    return [request for request in api.requests if not _is_token_request(request)]


def test_a_run_pulls_uploads_the_warehouse_and_writes_the_snapshot() -> None:
    """Status ok, warehouse and snapshot stored, profile ok, lease released."""
    world, api, deps = _setup()
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    assert world.snapshots.version_count(keys.warehouse_key(USER_A)) == 1
    snapshot = world.snapshots.read_latest(USER_A)
    expected = FixtureSnapshotBuilder(Path("tests/fixtures/api/normal_day.json")).build(
        USER_A, Path("unused")
    )
    assert snapshot == expected
    assert world.table.get_user(USER_A) == UserRecord(sync_state="ok", stale=False)
    assert world.table.acquire_lease(USER_A, "next", world.clock.now(), 10)
    assert _data_requests(api)


def test_the_second_run_starts_from_the_uploaded_warehouse(tmp_path: Path) -> None:
    """The file from run one is downloaded and extended by run two."""
    world, _api, deps = _setup()
    handler({"sub": USER_A}, deps)
    world.clock.advance(3600)
    handler({"sub": USER_A}, deps)
    copy = tmp_path / "w.duckdb"
    assert world.snapshots.download_warehouse(USER_A, copy)
    connection = duckdb.connect(str(copy), read_only=True)
    try:
        starts = connection.execute(
            "select count(*) from sync_log where endpoint = '_run' and status = 'start'"
        ).fetchone()
    finally:
        connection.close()
    assert starts == (2,)


def test_a_busy_lease_exits_cleanly_and_keeps_the_other_holders_lease() -> None:
    """Status lease_busy, no request, no write, and the lease stays held."""
    world, api, deps = _setup()
    assert world.table.acquire_lease(USER_A, "other", world.clock.now(), 360)
    before = world.snapshots.dump()
    assert handler({"sub": USER_A}, deps) == {"status": "lease_busy"}
    assert api.requests == []
    assert world.snapshots.dump() == before
    assert not world.table.acquire_lease(USER_A, "third", world.clock.now(), 10)
    assert '"status": "lease_busy"' in world.lines[-1]


def test_an_expired_lease_can_be_taken() -> None:
    """A crashed run does not block the user forever."""
    world, _api, deps = _setup()
    world.table.acquire_lease(USER_A, "crashed", world.clock.now(), 360)
    world.clock.advance(361)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}


def test_the_lease_is_released_when_the_run_fails() -> None:
    """An unexpected failure marks the user in error, re-raises, and frees the lease."""
    world, api, deps = _setup()

    def boom(request: HttpRequest) -> HttpResponse | None:
        raise RuntimeError("synthetic failure")

    api.add(boom)
    with pytest.raises(RuntimeError):
        handler({"sub": USER_A}, deps)
    assert world.table.get_user(USER_A) == UserRecord(sync_state="error", stale=True)
    assert world.table.acquire_lease(USER_A, "next", world.clock.now(), 10)
    assert '"error": "RuntimeError"' in world.lines[-1]
    assert world.snapshots.version_count(keys.warehouse_key(USER_A)) == 0


def test_a_refresh_writes_the_new_pair_before_it_is_used() -> None:
    """The vault holds the new pair when the first data request is sent."""
    world, api, deps = _setup()
    _expire(world)
    seen: list[tuple[str, str | None]] = []

    def token(request: HttpRequest) -> HttpResponse | None:
        if not _is_token_request(request):
            return None
        stored = world.vault.read(USER_A)
        assert stored is not None and stored.refresh_token == "old-refresh"
        return _new_pair()

    def data(request: HttpRequest) -> HttpResponse | None:
        stored = world.vault.read(USER_A)
        header = request.headers["Authorization"]
        seen.append((header, None if stored is None else stored.access_token))
        return None

    api.add(token)
    api.add(data)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    assert len([r for r in api.requests if _is_token_request(r)]) == 1
    assert world.vault.writes == [USER_A]
    assert seen
    assert all(header == "Bearer new-access" and stored == "new-access" for header, stored in seen)
    pair = world.vault.read(USER_A)
    assert pair is not None and pair.refresh_token == "new-refresh"


def test_a_failed_vault_write_stops_before_any_data_request() -> None:
    """When the new pair cannot be stored, the new access token is never used."""
    world, api, deps = _setup()
    _expire(world)
    api.add(lambda request: _new_pair() if _is_token_request(request) else None)

    def fail(sub: object, tokens: object) -> None:
        raise OSError("vault unavailable")

    world.vault.write = fail
    with pytest.raises(OSError):
        handler({"sub": USER_A}, deps)
    assert _data_requests(api) == []


def test_a_401_refreshes_once_and_stores_the_new_pair() -> None:
    """The retry after a 401 also goes through the vault."""
    world, api, deps = _setup()
    first = {"done": False}

    def unauthorized_once(request: HttpRequest) -> HttpResponse | None:
        if _is_token_request(request):
            return _new_pair()
        if not first["done"]:
            first["done"] = True
            return HttpResponse(401, b"{}", {})
        return None

    api.add(unauthorized_once)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    pair = world.vault.read(USER_A)
    assert pair is not None and pair.access_token == "new-access"


@pytest.mark.parametrize("lose_response", [False, True])
def test_a_lost_refresh_marks_needs_reauth_and_stops(lose_response: bool) -> None:
    """A spent refresh token ends the run, and later runs skip the user."""
    world, api, deps = _setup()
    _expire(world)
    calls = {"token": 0}

    def token(request: HttpRequest) -> HttpResponse | None:
        if not _is_token_request(request):
            return None
        calls["token"] += 1
        if lose_response and calls["token"] == 1:
            raise NetworkError("network error")
        return HttpResponse(400, b'{"error":"invalid_grant"}', {})

    api.add(token)
    assert handler({"sub": USER_A}, deps) == {"status": "needs_reauth"}
    assert _data_requests(api) == []
    assert world.table.get_user(USER_A) == UserRecord(
        needs_reauth=True, sync_state="error", stale=True
    )
    assert world.snapshots.version_count(keys.warehouse_key(USER_A)) == 0
    assert world.snapshots.version_count(keys.snapshot_key(USER_A)) == 2
    assert world.vault.writes == []
    requests_before = len(api.requests)
    assert handler({"sub": USER_A}, deps) == {"status": "skipped_needs_reauth"}
    assert len(api.requests) == requests_before


def test_missing_tokens_need_reauth() -> None:
    """A user with no stored pair is asked to reconnect."""
    world, api, deps = _setup()
    world.vault.delete(USER_A)
    assert handler({"sub": USER_A}, deps) == {"status": "needs_reauth"}
    assert api.requests == []


@pytest.mark.parametrize(
    ("prepare", "status"),
    [
        ("disconnected", "skipped_disconnected"),
        ("deleted", "skipped_unknown_user"),
        ("no_consent", "skipped_no_consent"),
        ("old_consent", "skipped_no_consent"),
    ],
)
def test_users_who_must_not_sync_are_skipped(prepare: str, status: str) -> None:
    """Disconnected, deleted, and unconsented users cost no request and write nothing."""
    world, api, deps = _setup()
    before = world.snapshots.dump()
    if prepare == "disconnected":
        world.table.mark_disconnected(USER_A)
    elif prepare == "deleted":
        world.table.delete_user_items(USER_A)
    elif prepare == "no_consent":
        world.table.delete_user_items(USER_A)
        world.table.mark_connected(USER_A)
    else:
        world.consent(USER_A, version="2025-01")
    assert handler({"sub": USER_A}, deps) == {"status": status}
    assert api.requests == []
    assert world.snapshots.dump() == before


@pytest.mark.parametrize(
    "event", [{}, {"sub": ""}, {"sub": "a/b"}, {"sub": "../x"}, {"sub": 5}, {"user_id": USER_A}]
)
def test_invalid_input_is_not_run(event: dict[str, object]) -> None:
    """The payload sub is checked with the same shape rule."""
    world, api, deps = _setup()
    assert handler(event, deps) == {"status": "invalid_input"}
    assert api.requests == []
    assert world.table.get_user(USER_A) == UserRecord(sync_state="ok")


def test_a_sync_only_changes_its_own_user() -> None:
    """B's objects, items, and pair are unchanged by a run for A."""
    world, api, deps = _setup()
    world.seed_user(USER_B, warehouse=False)
    prefix_b = keys.user_prefix(USER_B)
    objects = {n: v for n, v in world.snapshots.dump().items() if n.startswith(prefix_b)}
    items = world.table.items_of(USER_B)
    tokens = world.vault.read(USER_B)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    assert {n: v for n, v in world.snapshots.dump().items() if n.startswith(prefix_b)} == objects
    assert world.table.items_of(USER_B) == items
    assert world.vault.read(USER_B) == tokens


def _record_sync_modes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace ``run_sync`` with a spy that records the mode and leaves a warehouse file."""
    modes: list[str] = []

    def spy(settings: Settings, **kwargs: Any) -> None:
        modes.append(kwargs["mode"])
        settings.database_path.parent.mkdir(parents=True, exist_ok=True)
        settings.database_path.touch()

    monkeypatch.setattr(sync_job, "run_sync", spy)
    return modes


@pytest.mark.parametrize(
    ("extra", "has_warehouse", "expected"),
    [
        ({}, False, "backfill"),
        ({}, True, "incremental"),
        ({"mode": None}, False, "backfill"),
        ({"mode": None}, True, "incremental"),
        ({"mode": "backfill"}, True, "backfill"),
        ({"mode": "backfill"}, False, "backfill"),
        ({"mode": "incremental"}, False, "incremental"),
        ({"mode": "incremental"}, True, "incremental"),
    ],
)
def test_the_sync_mode_follows_the_payload_and_the_stored_warehouse(
    monkeypatch: pytest.MonkeyPatch,
    extra: dict[str, object],
    has_warehouse: bool,
    expected: str,
) -> None:
    """An explicit mode wins. Without one, only a missing warehouse starts a backfill."""
    modes = _record_sync_modes(monkeypatch)
    world, _api, deps = _setup()
    if has_warehouse:
        world.snapshots.put_object(keys.warehouse_key(USER_A), b"stored-warehouse")
    assert handler({"sub": USER_A, **extra}, deps) == {"status": "ok"}
    assert modes == [expected]


@pytest.mark.parametrize(
    "mode", ["full", "", "Backfill", " backfill", 123, 0, True, [], {}, ["backfill"]]
)
def test_an_invalid_mode_is_rejected_before_the_lease(
    monkeypatch: pytest.MonkeyPatch, mode: object
) -> None:
    """A bad mode returns invalid_input, takes no lease, calls nothing, and writes nothing."""
    modes = _record_sync_modes(monkeypatch)
    world, api, deps = _setup()
    before = world.snapshots.dump()
    assert handler({"sub": USER_A, "mode": mode}, deps) == {"status": "invalid_input"}
    assert modes == []
    assert api.requests == []
    assert world.snapshots.dump() == before
    assert world.table.get_user(USER_A) == UserRecord(sync_state="ok")
    assert world.table.acquire_lease(USER_A, "next", world.clock.now(), 10)
    assert '"status": "invalid_input"' in world.lines[-1]


def test_a_first_run_without_a_warehouse_backfills_then_the_next_run_is_incremental(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first run uploads a warehouse, so the second run falls back to incremental."""
    modes = _record_sync_modes(monkeypatch)
    world, _api, deps = _setup()
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    world.clock.advance(3600)
    assert handler({"sub": USER_A}, deps) == {"status": "ok"}
    assert modes == ["backfill", "incremental"]
