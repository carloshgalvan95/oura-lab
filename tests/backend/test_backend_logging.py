"""Log lines have fixed fields and never carry a token, a code, a state, or a health value."""

from __future__ import annotations

import json
import logging
import re
import urllib.parse
from typing import Any

import pytest
from tests.backend.backend_support import APP_RETURN_URI, USER_A, USER_B, World, event
from tests.support import FakeAPI

from oura_lab.auth import TokenSet
from oura_lab.backend import api_read, me_delete, oura_connect, sync_job
from oura_lab.backend.logs import LOG_FIELDS, USER_REF_CHARS, LogConfig, request_id_of, user_ref
from oura_lab.backend.memory import FakeClock, MemoryAppCredentials
from oura_lab.backend.system import SystemClock, SystemRandom
from oura_lab.http import HttpRequest, HttpResponse

ACCESS = "SENTINEL-ACCESS-TOKEN"
REFRESH = "SENTINEL-REFRESH-TOKEN"
SECRET = "SENTINEL-CLIENT-SECRET"
JWT = "SENTINEL-JWT-VALUE"
CODE = "SENTINEL-CODE"
STATE = "SENTINELSTATE" + "x" * 30
HEALTH = "SENTINEL-HEALTH-9137"
HEALTH_NUMBER = "7.31415926"
EMAIL = "sentinel.person@example.invalid"
SENTINELS = (ACCESS, REFRESH, SECRET, JWT, CODE, STATE, HEALTH, HEALTH_NUMBER, EMAIL)


def _with_noise(built: dict[str, Any]) -> dict[str, Any]:
    """Add the headers, claims, and query values a real request carries."""
    built["headers"] = {"authorization": f"Bearer {JWT}"}
    claims = built["requestContext"].get("authorizer", {}).get("jwt", {}).get("claims")
    if claims is not None:
        claims["email"] = EMAIL
    query = dict(built.get("queryStringParameters") or {})
    query.setdefault("code", CODE)
    query.setdefault("state", STATE)
    built["queryStringParameters"] = query
    built["body"] = json.dumps({"access_token": ACCESS, "client_secret": SECRET})
    return built


def _world() -> World:
    world = World()
    world.seed_user(USER_A, warehouse=False)
    world.table.release_lease(USER_A, "owner")
    world.credentials = MemoryAppCredentials(secret=SECRET)
    world.vault.write(USER_A, TokenSet(ACCESS, REFRESH, 2_000_000_000))
    block = {"id": "fatigue", "type": "line", "n": 3, "early": True, "caption": HEALTH}
    world.snapshots.write_latest(
        USER_A,
        {"schema_version": "1", "verdict": {"line": HEALTH_NUMBER}, "blocks": [block]},
    )
    return world


def _exercise_http(world: World) -> None:
    read = world.api_read()
    for route, path in [
        ("GET /v1/snapshot/latest", None),
        ("GET /v1/status", None),
        ("GET /v1/me/consent", None),
        ("GET /v1/blocks/{id}", {"id": "fatigue"}),
        ("GET /v1/blocks/{id}", {"id": HEALTH}),
        ("GET /v1/other", None),
    ]:
        api_read.handler(_with_noise(event(route, path=path)), read)
        api_read.handler(_with_noise(event(route, sub=None, path=path)), read)
    connect = world.connect()
    started = oura_connect.handler(_with_noise(event("POST /v1/oura/connect")), connect)
    url = json.loads(str(started["body"]))["authorize_url"]
    state = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["state"][0]
    code = world.oura.approve(url)
    for query in (
        {"code": CODE, "state": STATE},
        {"code": "x", "state": "short"},
        {"code": code, "state": state},
        {"code": code, "state": state},
    ):
        callback = event("GET /oauth/oura/callback", sub=None, query=query)
        oura_connect.handler(_with_noise(callback), connect)
    oura_connect.handler(_with_noise(event("POST /v1/oura/connect", sub=None)), connect)
    delete = world.me_delete()
    me_delete.handler(_with_noise(event("POST /v1/me/disconnect")), delete)
    me_delete.handler(_with_noise(event("DELETE /v1/me/data")), delete)
    me_delete.handler(_with_noise(event("DELETE /v1/me/data", sub=None)), delete)


def _exercise_sync(world: World) -> None:
    world.seed_user(USER_B, warehouse=False)
    world.table.release_lease(USER_B, "owner")
    world.vault.write(USER_B, TokenSet(ACCESS, REFRESH, int(world.clock.now()) - 10))
    api = FakeAPI()
    deps = world.sync(api.transport, api.sleep)
    token_failure = HttpResponse(400, json.dumps({"error": REFRESH}).encode(), {})
    api.add(lambda r: token_failure if r.url.endswith("/oauth/token") else None)
    sync_job.handler({"sub": USER_B}, deps)
    sync_job.handler({"sub": USER_B}, deps)
    sync_job.handler({"sub": f"{HEALTH}/x"}, deps)

    healthy = _world()
    healthy_api = FakeAPI()
    healthy_deps = healthy.sync(healthy_api.transport, healthy_api.sleep)
    healthy_api.add(
        lambda r: (
            HttpResponse(200, json.dumps({"data": HEALTH}).encode(), {})
            if not r.url.endswith("/oauth/token")
            else None
        )
    )
    sync_job.handler({"sub": USER_A}, healthy_deps)
    healthy.table.acquire_lease(USER_A, "other", healthy.clock.now(), 100)
    sync_job.handler({"sub": USER_A}, healthy_deps)

    broken = _world()
    broken_api = FakeAPI()

    def explode(request: HttpRequest) -> HttpResponse | None:
        raise RuntimeError(f"failed with {ACCESS} and {HEALTH}")

    broken_api.add(explode)
    with pytest.raises(RuntimeError):
        sync_job.handler({"sub": USER_A}, broken.sync(broken_api.transport, broken_api.sleep))
    world.lines.extend(healthy.lines)
    world.lines.extend(broken.lines)


def test_no_handler_or_sync_run_logs_a_secret_or_a_health_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Every sentinel is fed through every route and the sync job, and none is logged."""
    caplog.set_level(logging.DEBUG)
    world = _world()
    _exercise_http(world)
    _exercise_sync(world)
    emitted = "\n".join(world.lines)
    framework = caplog.text
    assert len(world.lines) > 20
    for sentinel in SENTINELS:
        assert sentinel not in emitted
        assert sentinel not in framework
    for raw in (USER_A, USER_B):
        assert raw not in emitted
        assert raw not in framework
    for pending in world.table.pending_states():
        assert pending.state not in emitted
        assert pending.code_verifier not in emitted
    assert APP_RETURN_URI not in emitted


def test_every_line_has_the_fixed_fields() -> None:
    """Each line is JSON with exactly the documented keys and plain value types."""
    world = _world()
    _exercise_http(world)
    _exercise_sync(world)
    assert world.lines
    for line in world.lines:
        record = json.loads(line)
        assert tuple(sorted(record)) == tuple(sorted(LOG_FIELDS))
        assert record["event"] in {"request", "sync"}
        assert isinstance(record["status"], int | str)
        assert isinstance(record["duration_ms"], int) and record["duration_ms"] >= 0
        assert re.fullmatch(r"[A-Za-z0-9._=-]{1,64}", record["request_id"])
        assert record["user"] is None or re.fullmatch(r"[0-9a-f]{12}", record["user"])
        assert record["error"] is None or re.fullmatch(r"[A-Za-z]+", record["error"])
        if record["event"] == "request":
            assert record["route"] in {
                "GET /v1/snapshot/latest",
                "GET /v1/status",
                "GET /v1/me/consent",
                "GET /v1/blocks/{id}",
                "POST /v1/oura/connect",
                "GET /oauth/oura/callback",
                "POST /v1/me/disconnect",
                "DELETE /v1/me/data",
                "unknown",
            }
            assert isinstance(record["status"], int)
        else:
            assert record["route"] == "sync"


def test_a_request_line_reports_route_status_user_and_duration() -> None:
    """One request gives one line with the expected values."""

    class Ticking(FakeClock):
        def now(self) -> float:
            self.advance(0.25)
            return super().now()

    world = World(clock=Ticking())
    deps = world.api_read()
    api_read.handler(event("GET /v1/status", request_id="req-42"), deps)
    (line,) = world.lines
    record = json.loads(line)
    assert record == {
        "event": "request",
        "route": "GET /v1/status",
        "status": 200,
        "duration_ms": 250,
        "request_id": "req-42",
        "user": user_ref("synthetic-salt", USER_A),
        "error": None,
    }


def test_user_reference_is_salted_short_and_stable() -> None:
    """The reference depends on the salt, differs per user, and hides the sub."""
    first = user_ref("salt-one", USER_A)
    assert len(first) == USER_REF_CHARS
    assert first == user_ref("salt-one", USER_A)
    assert first != user_ref("salt-two", USER_A)
    assert first != user_ref("salt-one", USER_B)
    assert USER_A not in first


def test_hostile_request_ids_and_routes_are_not_logged() -> None:
    """An odd request id becomes unknown, and an unknown route key is not echoed."""
    assert request_id_of({"requestContext": {"requestId": f"{HEALTH} x"}}) == "unknown"
    assert request_id_of({"requestContext": {"requestId": "a" * 65}}) == "unknown"
    assert request_id_of({}) == "unknown"
    world = World()
    api_read.handler(event(f"GET /v1/{HEALTH}", request_id="bad id"), world.api_read())
    (line,) = world.lines
    assert HEALTH not in line
    assert json.loads(line)["route"] == "unknown"
    assert json.loads(line)["request_id"] == "unknown"


def test_default_sink_writes_to_the_backend_logger(caplog: pytest.LogCaptureFixture) -> None:
    """Without an emit function the line goes to the ``oura_lab.backend`` logger."""
    caplog.set_level(logging.INFO, logger="oura_lab.backend")
    world = World()
    deps = world.api_read()
    plain = api_read.ApiReadDeps(
        snapshots=deps.snapshots,
        table=deps.table,
        clock=deps.clock,
        consent_text_version=deps.consent_text_version,
        log=LogConfig(salt="synthetic-salt"),
    )
    api_read.handler(event("GET /v1/status"), plain)
    assert [json.loads(record.message)["route"] for record in caplog.records] == ["GET /v1/status"]
    assert "synthetic-salt" not in repr(plain.log)


def test_system_clock_and_random() -> None:
    """The real sources return a time and distinct URL-safe tokens."""
    assert SystemClock().now() > 1_700_000_000
    random = SystemRandom()
    first, second = random.token(32), random.token(32)
    assert first != second
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", first)
