"""The in-memory ports keep the semantics the handlers rely on."""

from __future__ import annotations

from pathlib import Path

import pytest

from oura_lab.auth import TokenSet
from oura_lab.backend import keys
from oura_lab.backend.identity import Sub
from oura_lab.backend.memory import (
    DeterministicRandom,
    FakeClock,
    MemoryAccountDirectory,
    MemorySnapshotStore,
    MemoryTokenVault,
    MemoryUserTable,
)
from oura_lab.backend.ports import ConsentRecord, OAuthState, UserRecord

A = Sub("user-a")
B = Sub("user-a-2")


def test_snapshot_store_versions_and_prefix_delete(tmp_path: Path) -> None:
    """Delete removes every version under one prefix and nothing under a lookalike."""
    store = MemorySnapshotStore()
    store.write_latest(A, {"n": 1})
    store.write_latest(A, {"n": 2})
    store.write_latest(B, {"n": 3})
    source = tmp_path / "w.duckdb"
    source.write_bytes(b"warehouse")
    store.upload_warehouse(A, source)
    assert store.read_latest(A) == {"n": 2}
    assert store.version_count(keys.snapshot_key(A)) == 2
    assert store.delete_all(A) == 3
    assert store.read_latest(A) is None
    assert store.delete_all(A) == 0
    assert store.read_latest(B) == {"n": 3}
    assert not store.download_warehouse(A, tmp_path / "out.duckdb")


def test_warehouse_round_trip(tmp_path: Path) -> None:
    """Upload then download returns the latest bytes."""
    store = MemorySnapshotStore()
    source = tmp_path / "w.duckdb"
    source.write_bytes(b"one")
    store.upload_warehouse(A, source)
    source.write_bytes(b"two")
    store.upload_warehouse(A, source)
    target = tmp_path / "sub" / "out.duckdb"
    assert store.download_warehouse(A, target)
    assert target.read_bytes() == b"two"


def test_lease_is_exclusive_until_it_expires_or_is_released() -> None:
    """A held lease blocks others, expires by time, and only its owner releases it."""
    table = MemoryUserTable()
    assert table.acquire_lease(A, "one", now=100, ttl_seconds=60)
    assert not table.acquire_lease(A, "two", now=130, ttl_seconds=60)
    table.release_lease(A, "two")
    assert not table.acquire_lease(A, "two", now=130, ttl_seconds=60)
    assert table.acquire_lease(A, "two", now=161, ttl_seconds=60)
    table.release_lease(A, "two")
    assert table.acquire_lease(A, "three", now=162, ttl_seconds=60)
    assert table.acquire_lease(B, "one", now=100, ttl_seconds=60)


def test_oauth_state_works_once_and_expires() -> None:
    """Consume returns the record once, and an expired record never."""
    table = MemoryUserTable()
    state = "s" * 43
    table.put_oauth_state(OAuthState(state=state, sub=A, code_verifier="v" * 43, expires_at=200))
    first = table.consume_oauth_state(state, now=100)
    assert first is not None and first.sub == A
    assert table.consume_oauth_state(state, now=100) is None
    table.put_oauth_state(OAuthState(state=state, sub=A, code_verifier="v" * 43, expires_at=200))
    assert table.consume_oauth_state(state, now=200) is None
    assert table.consume_oauth_state(state, now=100) is None
    assert table.consume_oauth_state("bad state", now=100) is None


def test_profile_updates_touch_only_existing_profiles() -> None:
    """Sync and disconnect writes never create a profile for an unknown or deleted user."""
    table = MemoryUserTable()
    table.record_sync(A, "ok", False)
    table.mark_needs_reauth(A)
    table.mark_disconnected(A)
    assert table.get_user(A) is None
    table.mark_connected(A)
    table.record_sync(A, "error", True)
    table.mark_needs_reauth(A)
    table.mark_disconnected(A)
    assert table.get_user(A) == UserRecord(
        needs_reauth=True, sync_state="error", stale=True, disconnected=True
    )
    table.mark_connected(A)
    assert table.get_user(A) == UserRecord(sync_state="error", stale=True)


def test_delete_user_items_is_scoped_and_idempotent() -> None:
    """Only the partition of one user is removed."""
    table = MemoryUserTable()
    for sub in (A, B):
        table.mark_connected(sub)
        table.put_consent(sub, ConsentRecord("v1", ("daily",), 1))
        table.acquire_lease(sub, "o", 0, 10)
    table.delete_user_items(A)
    table.delete_user_items(A)
    assert table.items_of(A) == {}
    assert set(table.items_of(B)) == {keys.PROFILE_SK, keys.CONSENT_SK, keys.LEASE_SK}


def test_vault_and_directory_delete_are_idempotent() -> None:
    """Deleting twice is not an error."""
    vault = MemoryTokenVault()
    vault.write(A, TokenSet("a", "r", 1))
    vault.delete(A)
    vault.delete(A)
    assert vault.read(A) is None
    directory = MemoryAccountDirectory()
    directory.add(A)
    directory.delete_user(A)
    directory.delete_user(A)
    assert not directory.exists(A)


def test_clock_and_random_are_deterministic() -> None:
    """The same seed gives the same tokens, of the expected length and alphabet."""
    first = DeterministicRandom("x")
    second = DeterministicRandom("x")
    tokens = [first.token(32), first.token(48)]
    assert tokens == [second.token(32), second.token(48)]
    assert len(tokens[0]) == 43 and len(tokens[1]) == 64
    assert tokens[0] != tokens[1]
    assert set("".join(tokens)) <= set(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    )
    with pytest.raises(ValueError):
        first.token(65)
    clock = FakeClock(10.0)
    clock.advance(5)
    assert clock.now() == 15.0
