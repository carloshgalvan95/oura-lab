"""The DynamoDB adapter against a botocore stubber."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from botocore.stub import Stubber
from tests.backend import aws_support
from tests.backend.backend_support import USER_A, USER_B

from oura_lab.backend import keys
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.ports import ConsentRecord, OAuthState, UserRecord

TABLE = "synthetic-table"
STATE = "s" * 43


@pytest.fixture
def stubbed() -> Iterator[tuple[DynamoUserTable, Stubber]]:
    client = aws_support.dynamodb()
    with Stubber(client) as stubber:
        yield DynamoUserTable(client, TABLE), stubber
        stubber.assert_no_pending_responses()


def _key(pk: str, sk: str) -> dict[str, dict[str, str]]:
    return {"pk": {"S": pk}, "sk": {"S": sk}}


def test_get_user_reads_the_profile_item(stubbed: tuple[DynamoUserTable, Stubber]) -> None:
    """The profile of the caller is read with a consistent read."""
    table, stubber = stubbed
    stubber.add_response(
        "get_item",
        {
            "Item": {
                **_key(f"USER#{USER_A}", "PROFILE"),
                "needs_reauth": {"BOOL": True},
                "sync_state": {"S": "error"},
                "stale": {"BOOL": True},
                "disconnected": {"BOOL": False},
            }
        },
        {
            "TableName": TABLE,
            "Key": _key(f"USER#{USER_A}", "PROFILE"),
            "ConsistentRead": True,
        },
    )
    assert table.get_user(USER_A) == UserRecord(
        needs_reauth=True, sync_state="error", stale=True, disconnected=False
    )


def test_get_user_unknown_is_none(stubbed: tuple[DynamoUserTable, Stubber]) -> None:
    """A user the table does not know is None."""
    table, stubber = stubbed
    stubber.add_response("get_item", {})
    assert table.get_user(USER_B) is None


def test_get_user_rejects_an_unknown_sync_state(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """A stored value outside the contract is an error, not a guess."""
    table, stubber = stubbed
    stubber.add_response(
        "get_item",
        {
            "Item": {
                "needs_reauth": {"BOOL": False},
                "sync_state": {"S": "paused"},
                "stale": {"BOOL": False},
                "disconnected": {"BOOL": False},
            }
        },
    )
    with pytest.raises(ValueError, match="sync_state"):
        table.get_user(USER_A)


def test_get_consent_reads_version_scopes_and_time(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """The consent item maps to a record."""
    table, stubber = stubbed
    stubber.add_response(
        "get_item",
        {
            "Item": {
                "text_version": {"S": "2026-12"},
                "scopes": {"L": [{"S": "daily"}, {"S": "heartrate"}]},
                "accepted_at": {"N": "1800000000"},
            }
        },
        {
            "TableName": TABLE,
            "Key": _key(f"USER#{USER_A}", "CONSENT"),
            "ConsistentRead": True,
        },
    )
    record = table.get_consent(USER_A)
    assert record is not None
    assert (record.text_version, record.scopes, record.accepted_at) == (
        "2026-12",
        ("daily", "heartrate"),
        1_800_000_000,
    )


def test_put_consent_writes_the_consent_item(stubbed: tuple[DynamoUserTable, Stubber]) -> None:
    """The record is one item under the caller's partition, with a list of scopes."""
    table, stubber = stubbed
    stubber.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": {
                **_key(f"USER#{USER_A}", "CONSENT"),
                "text_version": {"S": "2026-12"},
                "scopes": {"L": [{"S": "daily"}, {"S": "heartrate"}]},
                "accepted_at": {"N": "1800000000"},
            },
        },
    )
    table.put_consent(USER_A, ConsentRecord("2026-12", ("daily", "heartrate"), 1_800_000_000))


def test_mark_connected_creates_or_updates_the_profile(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """Connect clears both flags and keeps an existing sync state."""
    table, stubber = stubbed
    stubber.add_response(
        "update_item",
        {},
        {
            "TableName": TABLE,
            "Key": _key(f"USER#{USER_A}", "PROFILE"),
            "UpdateExpression": (
                "SET #disconnected = :no, #reauth = :no, "
                "#sync_state = if_not_exists(#sync_state, :idle), "
                "#stale = if_not_exists(#stale, :no)"
            ),
            "ExpressionAttributeNames": {
                "#disconnected": "disconnected",
                "#reauth": "needs_reauth",
                "#sync_state": "sync_state",
                "#stale": "stale",
            },
            "ExpressionAttributeValues": {":no": {"BOOL": False}, ":idle": {"S": "idle"}},
        },
    )
    table.mark_connected(USER_A)


@pytest.mark.parametrize(
    ("method", "flag"),
    [("mark_disconnected", "disconnected"), ("mark_needs_reauth", "needs_reauth")],
)
def test_flag_updates_need_an_existing_profile(
    stubbed: tuple[DynamoUserTable, Stubber], method: str, flag: str
) -> None:
    """The update is conditional, so it never creates a profile for an unknown user."""
    table, stubber = stubbed
    stubber.add_response(
        "update_item",
        {},
        {
            "TableName": TABLE,
            "Key": _key(f"USER#{USER_A}", "PROFILE"),
            "UpdateExpression": "SET #flag = :yes",
            "ConditionExpression": "attribute_exists(#pk)",
            "ExpressionAttributeNames": {"#flag": flag, "#pk": "pk"},
            "ExpressionAttributeValues": {":yes": {"BOOL": True}},
        },
    )
    getattr(table, method)(USER_A)
    stubber.add_client_error("update_item", service_error_code="ConditionalCheckFailedException")
    getattr(table, method)(USER_B)


def test_record_sync_is_conditional_and_other_errors_propagate(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """A missing profile is a no-op, and a throttle is not swallowed."""
    table, stubber = stubbed
    stubber.add_client_error("update_item", service_error_code="ConditionalCheckFailedException")
    table.record_sync(USER_A, "ok", False)
    stubber.add_client_error("update_item", service_error_code="ProvisionedThroughputExceeded")
    with pytest.raises(Exception, match="ProvisionedThroughputExceeded"):
        table.record_sync(USER_A, "ok", False)


def test_acquire_lease_is_a_conditional_put(stubbed: tuple[DynamoUserTable, Stubber]) -> None:
    """The lease is taken only when none exists or the old one has expired."""
    table, stubber = stubbed
    stubber.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": {
                **_key(f"USER#{USER_A}", "LEASE"),
                "owner": {"S": "run-1"},
                "expires_at": {"N": "1800000360"},
            },
            "ConditionExpression": "attribute_not_exists(#pk) OR #expires <= :now",
            "ExpressionAttributeNames": {"#pk": "pk", "#expires": "expires_at"},
            "ExpressionAttributeValues": {":now": {"N": "1800000000"}},
        },
    )
    assert table.acquire_lease(USER_A, "run-1", 1_800_000_000.0, 360) is True
    stubber.add_client_error("put_item", service_error_code="ConditionalCheckFailedException")
    assert table.acquire_lease(USER_A, "run-2", 1_800_000_001.0, 360) is False


def test_release_lease_only_for_the_owner(stubbed: tuple[DynamoUserTable, Stubber]) -> None:
    """The delete carries an owner condition, and a lost race is not an error."""
    table, stubber = stubbed
    stubber.add_response(
        "delete_item",
        {},
        {
            "TableName": TABLE,
            "Key": _key(f"USER#{USER_A}", "LEASE"),
            "ConditionExpression": "#owner = :owner",
            "ExpressionAttributeNames": {"#owner": "owner"},
            "ExpressionAttributeValues": {":owner": {"S": "run-1"}},
        },
    )
    table.release_lease(USER_A, "run-1")
    stubber.add_client_error("delete_item", service_error_code="ConditionalCheckFailedException")
    table.release_lease(USER_A, "someone-else")


def test_put_oauth_state_binds_the_state_to_the_user(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """The state is its own partition, with the user, verifier, and expiry."""
    table, stubber = stubbed
    stubber.add_response(
        "put_item",
        {},
        {
            "TableName": TABLE,
            "Item": {
                **_key(f"OAUTH#{STATE}", "STATE"),
                "sub": {"S": USER_A},
                "code_verifier": {"S": "synthetic-verifier"},
                "expires_at": {"N": "1800000600"},
            },
        },
    )
    table.put_oauth_state(
        OAuthState(
            state=STATE, sub=USER_A, code_verifier="synthetic-verifier", expires_at=1_800_000_600
        )
    )


def test_consume_oauth_state_deletes_and_returns_the_item(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """The delete returns the old item, so the state works once."""
    table, stubber = stubbed
    stubber.add_response(
        "delete_item",
        {
            "Attributes": {
                "sub": {"S": USER_A},
                "code_verifier": {"S": "synthetic-verifier"},
                "expires_at": {"N": "1800000600"},
            }
        },
        {
            "TableName": TABLE,
            "Key": _key(f"OAUTH#{STATE}", "STATE"),
            "ReturnValues": "ALL_OLD",
        },
    )
    record = table.consume_oauth_state(STATE, 1_800_000_100.0)
    assert record is not None
    assert (record.sub, record.code_verifier, record.expires_at) == (
        USER_A,
        "synthetic-verifier",
        1_800_000_600,
    )
    stubber.add_response("delete_item", {})
    assert table.consume_oauth_state(STATE, 1_800_000_100.0) is None


def test_consume_expired_state_is_none_but_still_deleted(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """An expired item is returned by the delete and then rejected."""
    table, stubber = stubbed
    stubber.add_response(
        "delete_item",
        {
            "Attributes": {
                "sub": {"S": USER_A},
                "code_verifier": {"S": "synthetic-verifier"},
                "expires_at": {"N": "1800000600"},
            }
        },
    )
    assert table.consume_oauth_state(STATE, 1_800_000_600.0) is None


def test_consume_malformed_state_never_reaches_the_table(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """A state with the wrong shape is rejected before any request."""
    table, _ = stubbed
    assert table.consume_oauth_state("short", 1_800_000_000.0) is None
    assert table.consume_oauth_state("../" + "x" * 40, 1_800_000_000.0) is None


def test_delete_user_items_queries_one_partition_and_deletes_each_item(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """Only the caller's partition is queried, across pages, then every item is deleted."""
    table, stubber = stubbed
    pk = keys.user_pk(USER_A)
    query = {
        "TableName": TABLE,
        "KeyConditionExpression": "#pk = :pk",
        "ExpressionAttributeNames": {"#pk": "pk", "#sk": "sk"},
        "ExpressionAttributeValues": {":pk": {"S": pk}},
        "ProjectionExpression": "#sk",
        "ConsistentRead": True,
    }
    stubber.add_response(
        "query",
        {"Items": [{"sk": {"S": "PROFILE"}}], "LastEvaluatedKey": _key(pk, "PROFILE")},
        query,
    )
    stubber.add_response(
        "query",
        {"Items": [{"sk": {"S": "CONSENT"}}, {"sk": {"S": "LEASE"}}]},
        {**query, "ExclusiveStartKey": _key(pk, "PROFILE")},
    )
    for sort_key in ("PROFILE", "CONSENT", "LEASE"):
        stubber.add_response("delete_item", {}, {"TableName": TABLE, "Key": _key(pk, sort_key)})
    table.delete_user_items(USER_A)


def test_delete_user_items_with_no_items_deletes_nothing(
    stubbed: tuple[DynamoUserTable, Stubber],
) -> None:
    """Deleting twice is safe."""
    table, stubber = stubbed
    stubber.add_response("query", {"Items": []})
    table.delete_user_items(USER_B)
