"""``UserTable`` over one DynamoDB table.

Layout: partition key ``pk`` and sort key ``sk``, both strings. A user's items
share ``USER#{sub}`` and use the sort keys in ``keys``. An OAuth state is its
own partition, ``OAUTH#{state}``. ``expires_at`` is the table's TTL attribute,
so an expired lease or state is removed by DynamoDB some time after it expires.
The code checks the expiry itself and never relies on the removal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from botocore.exceptions import ClientError

from oura_lab.backend import keys
from oura_lab.backend.aws.errors import error_code
from oura_lab.backend.identity import Sub, parse_sub
from oura_lab.backend.ports import ConsentRecord, OAuthState, SyncState, UserRecord

if TYPE_CHECKING:
    from types_boto3_dynamodb import DynamoDBClient
    from types_boto3_dynamodb.type_defs import AttributeValueTypeDef, QueryOutputTypeDef

Item = dict[str, "AttributeValueTypeDef"]
_SYNC_STATES: tuple[SyncState, ...] = ("ok", "idle", "error")
_CONDITION_FAILED = "ConditionalCheckFailedException"


class DynamoUserTable:
    """User, consent, lease, and OAuth state items."""

    def __init__(self, client: DynamoDBClient, table_name: str) -> None:
        self._client = client
        self._table = table_name

    def get_user(self, sub: Sub) -> UserRecord | None:
        """Return the profile, or None for a user the table does not know."""
        item = self._get(keys.user_pk(sub), keys.PROFILE_SK)
        if item is None:
            return None
        return UserRecord(
            needs_reauth=_bool(item, "needs_reauth"),
            sync_state=_sync_state(item),
            stale=_bool(item, "stale"),
            disconnected=_bool(item, "disconnected"),
        )

    def mark_connected(self, sub: Sub) -> None:
        """Create the profile when needed, clear disconnected and needs_reauth."""
        self._client.update_item(
            TableName=self._table,
            Key=_key(keys.user_pk(sub), keys.PROFILE_SK),
            UpdateExpression=(
                "SET #disconnected = :no, #reauth = :no, "
                "#sync_state = if_not_exists(#sync_state, :idle), "
                "#stale = if_not_exists(#stale, :no)"
            ),
            ExpressionAttributeNames={
                "#disconnected": "disconnected",
                "#reauth": "needs_reauth",
                "#sync_state": "sync_state",
                "#stale": "stale",
            },
            ExpressionAttributeValues={":no": {"BOOL": False}, ":idle": {"S": "idle"}},
        )

    def mark_disconnected(self, sub: Sub) -> None:
        """Set disconnected on an existing profile. Does nothing without one."""
        self._update_existing(
            sub,
            "SET #flag = :yes",
            {"#flag": "disconnected"},
            {":yes": {"BOOL": True}},
        )

    def mark_needs_reauth(self, sub: Sub) -> None:
        """Set needs_reauth on an existing profile. Does nothing without one."""
        self._update_existing(
            sub,
            "SET #flag = :yes",
            {"#flag": "needs_reauth"},
            {":yes": {"BOOL": True}},
        )

    def record_sync(self, sub: Sub, sync_state: SyncState, stale: bool) -> None:
        """Store a sync outcome on an existing profile. Does nothing without one."""
        self._update_existing(
            sub,
            "SET #sync_state = :state, #stale = :stale",
            {"#sync_state": "sync_state", "#stale": "stale"},
            {":state": {"S": sync_state}, ":stale": {"BOOL": stale}},
        )

    def get_consent(self, sub: Sub) -> ConsentRecord | None:
        """Return the stored consent, or None."""
        item = self._get(keys.user_pk(sub), keys.CONSENT_SK)
        if item is None:
            return None
        scopes = [entry["S"] for entry in item.get("scopes", {}).get("L", []) if "S" in entry]
        return ConsentRecord(
            text_version=_string(item, "text_version"),
            scopes=tuple(scopes),
            accepted_at=_number(item, "accepted_at"),
        )

    def put_consent(self, sub: Sub, record: ConsentRecord) -> None:
        """Store the consent record, replacing any earlier one."""
        self._client.put_item(
            TableName=self._table,
            Item={
                **_key(keys.user_pk(sub), keys.CONSENT_SK),
                "text_version": {"S": record.text_version},
                "scopes": {"L": [{"S": scope} for scope in record.scopes]},
                "accepted_at": {"N": str(record.accepted_at)},
            },
        )

    def acquire_lease(self, sub: Sub, owner: str, now: float, ttl_seconds: int) -> bool:
        """Take the sync lease when it is free or expired. Return whether it was taken."""
        current = int(now)
        try:
            self._client.put_item(
                TableName=self._table,
                Item={
                    **_key(keys.user_pk(sub), keys.LEASE_SK),
                    "owner": {"S": owner},
                    "expires_at": {"N": str(current + ttl_seconds)},
                },
                ConditionExpression="attribute_not_exists(#pk) OR #expires <= :now",
                ExpressionAttributeNames={"#pk": "pk", "#expires": "expires_at"},
                ExpressionAttributeValues={":now": {"N": str(current)}},
            )
        except ClientError as error:
            if error_code(error) == _CONDITION_FAILED:
                return False
            raise
        return True

    def release_lease(self, sub: Sub, owner: str) -> None:
        """Release the lease when ``owner`` holds it."""
        try:
            self._client.delete_item(
                TableName=self._table,
                Key=_key(keys.user_pk(sub), keys.LEASE_SK),
                ConditionExpression="#owner = :owner",
                ExpressionAttributeNames={"#owner": "owner"},
                ExpressionAttributeValues={":owner": {"S": owner}},
            )
        except ClientError as error:
            if error_code(error) != _CONDITION_FAILED:
                raise

    def put_oauth_state(self, record: OAuthState) -> None:
        """Store a pending authorization."""
        self._client.put_item(
            TableName=self._table,
            Item={
                **_key(keys.oauth_state_pk(record.state), keys.OAUTH_STATE_SK),
                "sub": {"S": record.sub},
                "code_verifier": {"S": record.code_verifier},
                "expires_at": {"N": str(record.expires_at)},
            },
        )

    def consume_oauth_state(self, state: str, now: float) -> OAuthState | None:
        """Return and delete a pending authorization.

        The delete returns the old item in the same request, so two callbacks
        with one state cannot both get it. An expired item is deleted too.
        """
        if not keys.is_valid_state(state):
            return None
        response = self._client.delete_item(
            TableName=self._table,
            Key=_key(keys.oauth_state_pk(state), keys.OAUTH_STATE_SK),
            ReturnValues="ALL_OLD",
        )
        item = cast(Item | None, response.get("Attributes"))
        if item is None:
            return None
        expires_at = _number(item, "expires_at")
        sub = parse_sub(_string(item, "sub"))
        if sub is None or expires_at <= now:
            return None
        return OAuthState(
            state=state,
            sub=sub,
            code_verifier=_string(item, "code_verifier"),
            expires_at=expires_at,
        )

    def delete_user_items(self, sub: Sub) -> None:
        """Delete every item stored for the user. Does nothing when there are none."""
        pk = keys.user_pk(sub)
        sort_keys: list[str] = []
        start: dict[str, AttributeValueTypeDef] | None = None
        while True:
            page = self._query_user(pk, start)
            sort_keys.extend(entry["sk"]["S"] for entry in page.get("Items", []))
            start = page.get("LastEvaluatedKey")
            if not start:
                break
        for sort_key in sort_keys:
            self._client.delete_item(TableName=self._table, Key=_key(pk, sort_key))

    def _query_user(
        self, pk: str, start: dict[str, AttributeValueTypeDef] | None
    ) -> QueryOutputTypeDef:
        names = {"#pk": "pk", "#sk": "sk"}
        values: dict[str, AttributeValueTypeDef] = {":pk": {"S": pk}}
        if start is None:
            return self._client.query(
                TableName=self._table,
                KeyConditionExpression="#pk = :pk",
                ExpressionAttributeNames=names,
                ExpressionAttributeValues=values,
                ProjectionExpression="#sk",
                ConsistentRead=True,
            )
        return self._client.query(
            TableName=self._table,
            KeyConditionExpression="#pk = :pk",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
            ProjectionExpression="#sk",
            ConsistentRead=True,
            ExclusiveStartKey=start,
        )

    def _get(self, pk: str, sk: str) -> Item | None:
        response = self._client.get_item(
            TableName=self._table, Key=_key(pk, sk), ConsistentRead=True
        )
        return response.get("Item")

    def _update_existing(
        self,
        sub: Sub,
        expression: str,
        names: dict[str, str],
        values: dict[str, AttributeValueTypeDef],
    ) -> None:
        try:
            self._client.update_item(
                TableName=self._table,
                Key=_key(keys.user_pk(sub), keys.PROFILE_SK),
                UpdateExpression=expression,
                ConditionExpression="attribute_exists(#pk)",
                ExpressionAttributeNames={**names, "#pk": "pk"},
                ExpressionAttributeValues=values,
            )
        except ClientError as error:
            if error_code(error) != _CONDITION_FAILED:
                raise


def _key(pk: str, sk: str) -> dict[str, AttributeValueTypeDef]:
    return {"pk": {"S": pk}, "sk": {"S": sk}}


def _string(item: Item, name: str) -> str:
    value = item.get(name, {}).get("S")
    if not isinstance(value, str):
        raise ValueError(f"item is missing {name}")
    return value


def _number(item: Item, name: str) -> int:
    value = item.get(name, {}).get("N")
    if not isinstance(value, str):
        raise ValueError(f"item is missing {name}")
    return int(value)


def _bool(item: Item, name: str) -> bool:
    value = item.get(name, {}).get("BOOL")
    if not isinstance(value, bool):
        raise ValueError(f"item is missing {name}")
    return value


def _sync_state(item: Item) -> SyncState:
    value = _string(item, "sync_state")
    for state in _SYNC_STATES:
        if value == state:
            return state
    raise ValueError("item has an unknown sync_state")
