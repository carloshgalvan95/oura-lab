"""api-read routes: status codes, schemas, consent, and the missing token access."""

from __future__ import annotations

import dataclasses
import typing

import pytest
from tests.backend.backend_support import (
    CONSENT_VERSION,
    USER_A,
    USER_B,
    World,
    body_of,
    check,
    event,
)

from oura_lab.backend import api_read
from oura_lab.backend.api_read import ApiReadDeps, handler
from oura_lab.backend.ports import AppCredentials, OuraOAuth, TokenVault, UserRecord


def test_snapshot_returns_the_stored_document() -> None:
    """200 with the snapshot, valid against the snapshot schema."""
    world = World()
    world.consent(USER_A)
    stored = world.snapshot(USER_A)
    response = handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 200, "snapshot.schema.json") == stored


def test_snapshot_without_claims_is_401() -> None:
    """No sub gives the unauthorized error body."""
    world = World()
    response = handler(event("GET /v1/snapshot/latest", sub=None), world.api_read())
    body = check(response, 401, "error.schema.json")
    assert body == {"schema_version": "1", "error": "unauthorized"}


def test_snapshot_without_consent_is_403() -> None:
    """A user with no consent record gets no_consent, even with a snapshot stored."""
    world = World()
    world.snapshot(USER_A)
    response = handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 403, "error.schema.json")["error"] == "no_consent"


def test_snapshot_with_an_old_consent_text_is_403() -> None:
    """Consent to an older text version does not count."""
    world = World()
    world.consent(USER_A, version="2025-01")
    world.snapshot(USER_A)
    response = handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 403, "error.schema.json")["error"] == "no_consent"


def test_snapshot_missing_is_404() -> None:
    """Consent without a snapshot is not_found."""
    world = World()
    world.consent(USER_A)
    response = handler(event("GET /v1/snapshot/latest"), world.api_read())
    assert check(response, 404, "error.schema.json")["error"] == "not_found"


def test_status_defaults_for_a_new_user() -> None:
    """A user the table does not know is idle, current, and needs no reconnect."""
    response = handler(event("GET /v1/status"), World().api_read())
    assert check(response, 200, "status.schema.json") == {
        "schema_version": "1",
        "needs_reauth": False,
        "sync_state": "idle",
        "stale": False,
    }


def test_status_reads_the_user_record() -> None:
    """The stored flags are returned, and a disconnected user must reconnect."""
    world = World()
    world.table.put_user(USER_A, UserRecord(True, "error", True, False))
    response = handler(event("GET /v1/status"), world.api_read())
    assert check(response, 200, "status.schema.json") == {
        "schema_version": "1",
        "needs_reauth": True,
        "sync_state": "error",
        "stale": True,
    }
    world.table.put_user(USER_B, UserRecord(False, "ok", False, True))
    other = handler(event("GET /v1/status", sub=USER_B), world.api_read())
    assert check(other, 200, "status.schema.json")["needs_reauth"] is True


def test_status_without_claims_is_401() -> None:
    """Status needs an identity."""
    response = handler(event("GET /v1/status", sub=""), World().api_read())
    check(response, 401, "error.schema.json")


def test_consent_is_true_only_for_the_current_version() -> None:
    """consented follows the stored text version, and text_version is the current one."""
    world = World()
    no_record = handler(event("GET /v1/me/consent"), world.api_read())
    assert check(no_record, 200, "consent.schema.json") == {
        "schema_version": "1",
        "consented": False,
        "text_version": CONSENT_VERSION,
        "scopes": [],
    }
    world.consent(USER_A, version="2025-01")
    old = handler(event("GET /v1/me/consent"), world.api_read())
    assert check(old, 200, "consent.schema.json")["consented"] is False
    world.consent(USER_A)
    current = handler(event("GET /v1/me/consent"), world.api_read())
    assert check(current, 200, "consent.schema.json") == {
        "schema_version": "1",
        "consented": True,
        "text_version": CONSENT_VERSION,
        "scopes": ["daily", "heartrate"],
    }


def test_consent_without_claims_is_401() -> None:
    """Consent needs an identity."""
    response = handler(event("GET /v1/me/consent", sub="a/b"), World().api_read())
    check(response, 401, "error.schema.json")


def test_block_by_id() -> None:
    """200 with the block of that id, valid against the block schema."""
    world = World()
    world.consent(USER_A)
    stored = world.snapshot(USER_A)
    wanted = stored["blocks"][1]
    response = handler(
        event("GET /v1/blocks/{id}", path={"id": wanted["id"]}),
        world.api_read(),
    )
    body = check(response, 200, "chart-block.schema.json")
    assert {key: value for key, value in body.items() if key != "schema_version"} == wanted


def test_block_days_longer_than_stored_returns_the_stored_block() -> None:
    """The days query does not change the block in this step."""
    world = World()
    world.consent(USER_A)
    stored = world.snapshot(USER_A)
    block_id = stored["blocks"][0]["id"]
    plain = handler(event("GET /v1/blocks/{id}", path={"id": block_id}), world.api_read())
    longer = handler(
        event("GET /v1/blocks/{id}", path={"id": block_id}, query={"days": "9999"}),
        world.api_read(),
    )
    assert body_of(plain) == body_of(longer)


def test_block_errors() -> None:
    """401 without claims, 403 without consent, 404 for an unknown id or no snapshot."""
    world = World()
    path = {"id": "fatigue"}
    check(
        handler(event("GET /v1/blocks/{id}", sub=None, path=path), world.api_read()),
        401,
        "error.schema.json",
    )
    check(
        handler(event("GET /v1/blocks/{id}", path=path), world.api_read()),
        403,
        "error.schema.json",
    )
    world.consent(USER_A)
    no_snapshot = handler(event("GET /v1/blocks/{id}", path=path), world.api_read())
    assert check(no_snapshot, 404, "error.schema.json")["error"] == "not_found"
    world.snapshot(USER_A)
    unknown = handler(event("GET /v1/blocks/{id}", path={"id": "nope"}), world.api_read())
    assert check(unknown, 404, "error.schema.json")["error"] == "not_found"
    no_path = handler(event("GET /v1/blocks/{id}"), world.api_read())
    check(no_path, 404, "error.schema.json")


def test_unknown_route_is_404() -> None:
    """A route key api-read does not serve is not_found."""
    response = handler(event("GET /v1/other"), World().api_read())
    check(response, 404, "error.schema.json")


def test_unexpected_failure_is_a_generic_500() -> None:
    """The response carries no detail and the log carries only the class name."""

    class Broken:
        def read_latest(self, sub: object) -> None:
            raise RuntimeError("secret detail")

    world = World()
    world.consent(USER_A)
    deps = dataclasses.replace(world.api_read(), snapshots=Broken())  # type: ignore[arg-type]
    response = handler(event("GET /v1/snapshot/latest"), deps)
    assert response["statusCode"] == 500
    assert "secret detail" not in str(response) + "".join(world.lines)
    assert '"error": "RuntimeError"' in world.lines[-1]


def test_api_read_has_no_token_access() -> None:
    """Its dependency type and its module cannot reach tokens or app credentials."""
    hints = typing.get_type_hints(ApiReadDeps)
    forbidden = {TokenVault, AppCredentials, OuraOAuth}
    assert not forbidden & set(hints.values())
    namespace = vars(api_read).values()
    assert not [item for item in namespace if any(item is port for port in forbidden)]
    assert {field.name for field in dataclasses.fields(ApiReadDeps)} == {
        "snapshots",
        "table",
        "clock",
        "consent_text_version",
        "log",
    }


@pytest.mark.parametrize(
    "route", ["GET /v1/snapshot/latest", "GET /v1/status", "GET /v1/me/consent"]
)
def test_planted_user_ids_change_nothing(route: str) -> None:
    """A sub or user_id in the path, query, or body does not select another user."""
    world = World()
    world.consent(USER_A)
    world.snapshot(USER_A)
    world.snapshot(USER_B, "quiet_day.json")
    plain = handler(event(route), world.api_read())
    planted = handler(
        event(
            route,
            path={"id": "fatigue", "sub": USER_B, "user_id": USER_B},
            query={"sub": USER_B, "user_id": USER_B},
            body=f'{{"sub": "{USER_B}", "user_id": "{USER_B}"}}',
        ),
        world.api_read(),
    )
    assert body_of(plain) == body_of(planted)
