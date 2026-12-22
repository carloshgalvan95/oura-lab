"""Identity comes from the verified sub only, and keys derive from it."""

from __future__ import annotations

import pytest

from oura_lab.backend import keys
from oura_lab.backend.identity import Sub, Unauthorized, parse_sub, sub_from_event


def _event(sub: object) -> dict[str, object]:
    return {"requestContext": {"authorizer": {"jwt": {"claims": {"sub": sub}}}}}


def test_reads_the_sub_claim() -> None:
    """A well formed claim is returned as is."""
    assert sub_from_event(_event("0f3c-AB12")) == "0f3c-AB12"


@pytest.mark.parametrize(
    "event",
    [
        {},
        {"requestContext": {}},
        {"requestContext": {"authorizer": {}}},
        {"requestContext": {"authorizer": {"jwt": {}}}},
        {"requestContext": {"authorizer": {"jwt": {"claims": {}}}}},
        {"requestContext": {"authorizer": {"jwt": {"claims": "sub"}}}},
        {"requestContext": "x"},
        _event(None),
        _event(""),
        _event(42),
        _event(["a"]),
    ],
)
def test_missing_or_empty_claim_is_unauthorized(event: dict[str, object]) -> None:
    """Missing structure, an empty value, or a non string value gives 401."""
    with pytest.raises(Unauthorized):
        sub_from_event(event)


@pytest.mark.parametrize(
    "value",
    ["a/b", "..", "a.b", "a b", " a", "a\n", "a\nb", "a" * 129, "\u00e9a", "a%2Fb", "a_b", "../x"],
)
def test_malformed_sub_is_rejected(value: str) -> None:
    """Path characters, dots, whitespace, a trailing newline, and long values fail."""
    assert parse_sub(value) is None
    with pytest.raises(Unauthorized):
        sub_from_event(_event(value))


def test_sub_length_bounds() -> None:
    """One and 128 characters are accepted."""
    assert parse_sub("a") == "a"
    assert parse_sub("a" * 128) == "a" * 128


def test_planted_ids_are_not_read() -> None:
    """A user id in the path, query, or body changes nothing."""
    event = _event("real-sub")
    event.update(
        {
            "pathParameters": {"id": "fatigue", "sub": "other", "user_id": "other"},
            "queryStringParameters": {"sub": "other", "user_id": "other"},
            "body": '{"sub": "other", "user_id": "other"}',
            "rawPath": "/v1/users/other/snapshot",
        }
    )
    assert sub_from_event(event) == "real-sub"


def test_keys_derive_from_sub() -> None:
    """Object, table, and secret names all carry the sub."""
    sub = Sub("user-a")
    assert keys.user_prefix(sub) == "users/user-a/"
    assert keys.warehouse_key(sub) == "users/user-a/warehouse.duckdb"
    assert keys.snapshot_key(sub) == "users/user-a/snapshots/latest.json"
    assert keys.user_pk(sub) == "USER#user-a"
    assert keys.token_secret_name("oura-lab/dev", sub) == "oura-lab/dev/users/user-a/oura-tokens"
    assert keys.app_credentials_secret_name("oura-lab/dev") == "oura-lab/dev/oura-app"


def test_prefix_of_one_user_is_not_a_prefix_of_another() -> None:
    """A trailing slash keeps ``user-a`` from matching ``user-a-2``."""
    first = keys.user_prefix(Sub("user-a"))
    second = keys.warehouse_key(Sub("user-a-2"))
    assert not second.startswith(first)


def test_state_keys_validate_shape() -> None:
    """Only generated looking state values can build a key."""
    state = "A" * 43
    assert keys.oauth_state_pk(state) == f"OAUTH#{state}"
    for bad in ["", "short", "a/b" + "c" * 40, "a b" + "c" * 40, "x" * 129]:
        with pytest.raises(ValueError):
            keys.oauth_state_pk(bad)


def test_env_prefix_is_checked() -> None:
    """A prefix with upper case, dots, or an empty segment is rejected."""
    sub = Sub("user-a")
    for bad in ["", "Oura", "oura..lab", "oura//lab", "/oura", "oura/", "oura lab"]:
        with pytest.raises(ValueError):
            keys.token_secret_name(bad, sub)
        with pytest.raises(ValueError):
            keys.app_credentials_secret_name(bad)
