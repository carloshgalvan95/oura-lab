"""me-delete: disconnect and delete, both idempotent and scoped to the caller."""

from __future__ import annotations

from tests.backend.backend_support import USER_A, USER_B, World, check, event

from oura_lab.backend import keys
from oura_lab.backend.api_read import handler as read
from oura_lab.backend.me_delete import handler
from oura_lab.backend.ports import OuraOAuthError, UserRecord

DISCONNECT = "POST /v1/me/disconnect"
DELETE = "DELETE /v1/me/data"


def test_disconnect_stops_sync_and_drops_the_token_secret() -> None:
    """Ack, profile disconnected, pair gone, and nothing else touched."""
    world = World()
    world.seed_user(USER_A)
    before = world.snapshots.dump()
    response = handler(event(DISCONNECT), world.me_delete())
    assert check(response, 200, "ack.schema.json") == {"schema_version": "1", "done": True}
    assert world.vault.read(USER_A) is None
    user = world.table.get_user(USER_A)
    assert user is not None and user.disconnected
    assert world.oura.revoked == 1
    assert world.snapshots.dump() == before
    assert world.accounts.exists(USER_A)
    assert world.table.get_consent(USER_A) is not None
    status = read(event("GET /v1/status"), world.api_read())
    assert check(status, 200, "status.schema.json")["needs_reauth"] is True


def test_disconnect_is_idempotent_and_needs_no_profile() -> None:
    """A repeat, or a user the table does not know, is still an ack."""
    world = World()
    world.seed_user(USER_A)
    for _ in range(2):
        check(handler(event(DISCONNECT), world.me_delete()), 200, "ack.schema.json")
    assert world.oura.revoked == 1
    check(handler(event(DISCONNECT, sub=USER_B), world.me_delete()), 200, "ack.schema.json")
    assert world.table.get_user(USER_B) is None


def test_a_failed_revoke_does_not_keep_the_pair() -> None:
    """The pair is deleted even when Oura refuses the revoke."""

    class Refusing:
        def revoke(self, tokens: object) -> None:
            raise OuraOAuthError("no")

    world = World()
    world.seed_user(USER_A)
    deps = world.me_delete()
    object.__setattr__(deps, "oura", Refusing())
    check(handler(event(DISCONNECT), deps), 200, "ack.schema.json")
    assert world.vault.read(USER_A) is None


def test_delete_removes_objects_versions_items_secret_and_account() -> None:
    """Every trace of the caller is gone."""
    world = World()
    world.seed_user(USER_A)
    assert world.snapshots.version_count(keys.snapshot_key(USER_A)) == 2
    response = handler(event(DELETE), world.me_delete())
    assert check(response, 200, "ack.schema.json")["done"] is True
    assert world.snapshots.keys_under(keys.user_prefix(USER_A)) == []
    assert world.snapshots.version_count(keys.snapshot_key(USER_A)) == 0
    assert world.table.items_of(USER_A) == {}
    assert world.vault.read(USER_A) is None
    assert not world.accounts.exists(USER_A)


def test_delete_is_idempotent() -> None:
    """A second request, and a request for a user with nothing, are acks."""
    world = World()
    world.seed_user(USER_A)
    for _ in range(2):
        check(handler(event(DELETE), world.me_delete()), 200, "ack.schema.json")
    check(handler(event(DELETE, sub=USER_B), world.me_delete()), 200, "ack.schema.json")
    assert world.table.get_user(USER_A) is None
    assert world.table.get_user(USER_B) is None


def test_delete_leaves_other_users_byte_identical() -> None:
    """B's objects, versions, items, pair, and account do not change."""
    world = World()
    world.seed_user(USER_A)
    world.seed_user(USER_B)
    objects = {
        name: versions
        for name, versions in world.snapshots.dump().items()
        if name.startswith(keys.user_prefix(USER_B))
    }
    items = world.table.items_of(USER_B)
    tokens = world.vault.read(USER_B)
    handler(event(DELETE), world.me_delete())
    handler(event(DISCONNECT), world.me_delete())
    assert {
        name: versions
        for name, versions in world.snapshots.dump().items()
        if name.startswith(keys.user_prefix(USER_B))
    } == objects
    assert world.table.items_of(USER_B) == items
    assert world.vault.read(USER_B) == tokens
    assert world.accounts.exists(USER_B)


def test_delete_and_disconnect_require_identity() -> None:
    """No claims is a 401 and nothing is deleted."""
    world = World()
    world.seed_user(USER_A)
    for route in (DELETE, DISCONNECT):
        response = handler(event(route, sub=None), world.me_delete())
        assert check(response, 401, "error.schema.json")["error"] == "unauthorized"
    assert world.accounts.exists(USER_A)
    assert world.vault.read(USER_A) is not None


def test_a_planted_user_id_cannot_select_another_user() -> None:
    """A sub in the path, query, or body is ignored by delete."""
    world = World()
    world.seed_user(USER_A)
    world.seed_user(USER_B)
    handler(
        event(
            DELETE,
            path={"sub": USER_B, "user_id": USER_B},
            query={"sub": USER_B, "user_id": USER_B},
            body=f'{{"sub": "{USER_B}"}}',
        ),
        world.me_delete(),
    )
    assert world.accounts.exists(USER_B)
    assert world.table.get_user(USER_B) == UserRecord(sync_state="ok")
    assert not world.accounts.exists(USER_A)
