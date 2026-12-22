"""ADR 0013: a caller reaches only their own data, state, secret, and prefix."""

from __future__ import annotations

import urllib.parse

from tests.backend.backend_support import USER_A, USER_B, World, body_of, check, event

from oura_lab.backend import keys, me_delete, oura_connect
from oura_lab.backend.api_read import handler as read
from oura_lab.backend.ports import UserRecord


def _two_users() -> World:
    """Two users whose snapshots differ in an owner marker and in block n."""
    world = World()
    for sub, owner, n in ((USER_A, "a", 11), (USER_B, "b", 22)):
        world.seed_user(sub)
        block = {"id": "fatigue", "type": "line", "n": n, "early": False}
        world.snapshots.write_latest(
            sub, {"schema_version": "1", "owner": owner, "blocks": [block]}
        )
    world.table.put_user(USER_B, UserRecord(True, "error", True, False))
    return world


def test_reads_return_only_the_callers_data() -> None:
    """A's token sees A's snapshot, status, consent, and block, and B's sees B's."""
    world = _two_users()
    deps = world.api_read()
    for sub, owner, n, reauth in ((USER_A, "a", 11, False), (USER_B, "b", 22, True)):
        snapshot = read(event("GET /v1/snapshot/latest", sub=sub), deps)
        assert body_of(snapshot)["owner"] == owner
        status = read(event("GET /v1/status", sub=sub), deps)
        assert check(status, 200, "status.schema.json")["needs_reauth"] is reauth
        consent = read(event("GET /v1/me/consent", sub=sub), deps)
        assert check(consent, 200, "consent.schema.json")["consented"] is True
        block = read(event("GET /v1/blocks/{id}", sub=sub, path={"id": "fatigue"}), deps)
        assert body_of(block)["n"] == n


def test_losing_consent_of_one_user_does_not_open_or_close_the_other() -> None:
    """Deleting B's items makes B's reads 403 and leaves A's reads at 200."""
    world = _two_users()
    world.table.delete_user_items(USER_B)
    deps = world.api_read()
    denied = read(event("GET /v1/snapshot/latest", sub=USER_B), deps)
    assert check(denied, 403, "error.schema.json")["error"] == "no_consent"
    assert read(event("GET /v1/snapshot/latest", sub=USER_A), deps)["statusCode"] == 200


def test_connect_disconnect_and_delete_touch_only_the_caller() -> None:
    """A's connect, disconnect, and delete leave B's state, pair, and prefix identical."""
    world = _two_users()
    prefix_b = keys.user_prefix(USER_B)
    objects = {n: v for n, v in world.snapshots.dump().items() if n.startswith(prefix_b)}
    items = world.table.items_of(USER_B)
    tokens = world.vault.read(USER_B)

    connect = oura_connect.handler(event("POST /v1/oura/connect", USER_A), world.connect())
    check(connect, 200, "connect.schema.json")
    assert [pending.sub for pending in world.table.pending_states()] == [USER_A]
    me_delete.handler(event("POST /v1/me/disconnect", USER_A), world.me_delete())
    me_delete.handler(event("DELETE /v1/me/data", USER_A), world.me_delete())

    assert {n: v for n, v in world.snapshots.dump().items() if n.startswith(prefix_b)} == objects
    assert world.table.items_of(USER_B) == items
    assert world.vault.read(USER_B) == tokens
    assert world.accounts.exists(USER_B)
    assert world.vault.read(USER_A) is None
    assert world.snapshots.keys_under(keys.user_prefix(USER_A)) == []


def test_a_connect_state_belongs_to_the_caller_only() -> None:
    """The state in B's authorize URL is stored for B."""
    world = _two_users()
    response = oura_connect.handler(event("POST /v1/oura/connect", USER_B), world.connect())
    url = check(response, 200, "connect.schema.json")["authorize_url"]
    state = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["state"][0]
    consumed = world.table.consume_oauth_state(state, world.clock.now())
    assert consumed is not None and consumed.sub == USER_B
