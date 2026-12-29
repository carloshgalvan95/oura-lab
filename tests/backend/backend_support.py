"""Shared synthetic world for the backend tests. Nothing here is a measurement."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from oura_lab.auth import TokenSet
from oura_lab.backend import keys
from oura_lab.backend.api_read import ApiReadDeps
from oura_lab.backend.identity import Sub
from oura_lab.backend.logs import LogConfig
from oura_lab.backend.me_delete import MeDeleteDeps
from oura_lab.backend.memory import (
    DeterministicRandom,
    FakeClock,
    FakeOuraOAuth,
    MemoryAccountDirectory,
    MemoryAppCredentials,
    MemorySnapshotStore,
    MemoryTokenVault,
    MemoryUserTable,
)
from oura_lab.backend.oura_connect import ConnectDeps
from oura_lab.backend.ports import ConsentRecord, UserRecord
from oura_lab.backend.sync_job import FixtureSnapshotBuilder, SyncDeps
from oura_lab.http import Transport

ROOT = Path(__file__).resolve().parents[2]
SCHEMAS = ROOT / "api" / "schemas"
FIXTURES = ROOT / "tests" / "fixtures" / "api"

CONSENT_VERSION = "2026-12"
OURA_SCOPES = ("daily", "heartrate")
APP_RETURN_URI = "example-app://return"
STATE_TTL = 600
LEASE_TTL = 360
USER_A = Sub("11111111-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
USER_B = Sub("22222222-bbbb-4bbb-8bbb-bbbbbbbbbbbb")


def _registry() -> Registry[Any]:
    resources: list[tuple[str, Resource[Any]]] = []
    for path in SCHEMAS.glob("*.json"):
        contents = json.loads(path.read_text(encoding="utf-8"))
        resource: Resource[Any] = Resource.from_contents(
            contents, default_specification=DRAFT202012
        )
        resources.append((path.name, resource))
        resources.append((path.resolve().as_uri(), resource))
    return Registry().with_resources(resources)


def validator(name: str) -> Draft202012Validator:
    """Return a validator for one schema in ``api/schemas``."""
    schema = json.loads((SCHEMAS / name).read_text(encoding="utf-8"))
    return Draft202012Validator(schema, registry=_registry())


def load_fixture(name: str) -> dict[str, Any]:
    """Load a synthetic API fixture."""
    loaded: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return loaded


def body_of(response: dict[str, object]) -> Any:
    """Decode the JSON body of a response."""
    body = response["body"]
    assert isinstance(body, str)
    return json.loads(body)


def check(response: dict[str, object], status: int, schema: str) -> Any:
    """Assert the status, validate the body against ``schema``, and return the body."""
    assert response["statusCode"] == status
    body = body_of(response)
    validator(schema).validate(body)
    assert body["schema_version"] == "1"
    return body


def event(
    route_key: str,
    sub: object = USER_A,
    *,
    path: dict[str, str] | None = None,
    query: dict[str, str] | None = None,
    body: str | None = None,
    request_id: str = "req-1",
) -> dict[str, Any]:
    """Build an HTTP API payload format 2.0 event, with the claims API Gateway adds."""
    built: dict[str, Any] = {
        "version": "2.0",
        "routeKey": route_key,
        "rawPath": "/" + route_key.split(" ", 1)[1].strip("/"),
        "requestContext": {"requestId": request_id},
    }
    if sub is not None:
        built["requestContext"]["authorizer"] = {"jwt": {"claims": {"sub": sub}}}
    if path is not None:
        built["pathParameters"] = path
    if query is not None:
        built["queryStringParameters"] = query
    if body is not None:
        built["body"] = body
    return built


@dataclass
class World:
    """Fake ports and a shared log buffer."""

    clock: FakeClock = field(default_factory=FakeClock)
    snapshots: MemorySnapshotStore = field(default_factory=MemorySnapshotStore)
    table: MemoryUserTable = field(default_factory=MemoryUserTable)
    vault: MemoryTokenVault = field(default_factory=MemoryTokenVault)
    credentials: MemoryAppCredentials = field(default_factory=MemoryAppCredentials)
    accounts: MemoryAccountDirectory = field(default_factory=MemoryAccountDirectory)
    random: DeterministicRandom = field(default_factory=DeterministicRandom)
    lines: list[str] = field(default_factory=list)
    oura: FakeOuraOAuth = field(init=False)

    def __post_init__(self) -> None:
        self.oura = FakeOuraOAuth(self.clock)

    @property
    def log(self) -> LogConfig:
        """Log config that appends to ``lines``."""
        return LogConfig(salt="synthetic-salt", emit=self.lines.append)

    def api_read(self) -> ApiReadDeps:
        """Dependencies for the api-read handler."""
        return ApiReadDeps(
            snapshots=self.snapshots,
            table=self.table,
            clock=self.clock,
            consent_text_version=CONSENT_VERSION,
            log=self.log,
        )

    def connect(self) -> ConnectDeps:
        """Dependencies for the oura-connect handler."""
        return ConnectDeps(
            table=self.table,
            vault=self.vault,
            credentials=self.credentials,
            oura=self.oura,
            clock=self.clock,
            random=self.random,
            consent_text_version=CONSENT_VERSION,
            oura_scopes=OURA_SCOPES,
            app_return_uri=APP_RETURN_URI,
            state_ttl_seconds=STATE_TTL,
            log=self.log,
        )

    def me_delete(self) -> MeDeleteDeps:
        """Dependencies for the me-delete handler."""
        return MeDeleteDeps(
            snapshots=self.snapshots,
            table=self.table,
            vault=self.vault,
            oura=self.oura,
            accounts=self.accounts,
            clock=self.clock,
            log=self.log,
        )

    def sync(self, transport: Transport, sleep: Callable[[float], None]) -> SyncDeps:
        """Dependencies for the sync job, with a fake Oura API transport."""
        return SyncDeps(
            snapshots=self.snapshots,
            table=self.table,
            vault=self.vault,
            credentials=self.credentials,
            builder=FixtureSnapshotBuilder(FIXTURES / "normal_day.json"),
            clock=self.clock,
            random=self.random,
            consent_text_version=CONSENT_VERSION,
            lease_ttl_seconds=LEASE_TTL,
            log=self.log,
            transport=transport,
            sleep=sleep,
        )

    def seed_user(self, sub: Sub, *, warehouse: bool = True) -> None:
        """Give a user an account, consent, a profile, tokens, objects, and a lease."""
        self.accounts.add(sub)
        self.consent(sub)
        self.table.put_user(sub, UserRecord(sync_state="ok"))
        self.table.acquire_lease(sub, "owner", self.clock.now(), 60)
        self.vault.write(sub, TokenSet(f"access-of-{sub}", f"refresh-of-{sub}", 2_000_000_000))
        self.snapshot(sub)
        self.snapshots.write_latest(sub, {"schema_version": "1", "again": True})
        if warehouse:
            self.snapshots.put_object(keys.warehouse_key(sub), f"warehouse-of-{sub}".encode())

    def consent(self, sub: Sub, version: str = CONSENT_VERSION) -> None:
        """Seed a consent record."""
        self.table.put_consent(sub, ConsentRecord(version, OURA_SCOPES, 1))

    def snapshot(self, sub: Sub, name: str = "normal_day.json") -> dict[str, Any]:
        """Seed a latest snapshot from a fixture."""
        document = load_fixture(name)
        self.snapshots.write_latest(sub, document)
        return document
