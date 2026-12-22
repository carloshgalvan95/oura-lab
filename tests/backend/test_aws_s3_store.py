"""The S3 adapter against a botocore stubber. No network and no credential."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber
from tests.backend import aws_support
from tests.backend.backend_support import USER_A, USER_B

from oura_lab.backend import keys
from oura_lab.backend.aws.s3_store import S3SnapshotStore

BUCKET = "synthetic-bucket"


@pytest.fixture
def stubbed() -> Iterator[tuple[S3SnapshotStore, Stubber]]:
    client = aws_support.s3()
    with Stubber(client) as stubber:
        yield S3SnapshotStore(client, BUCKET), stubber
        stubber.assert_no_pending_responses()


def _body(payload: bytes) -> StreamingBody:
    return StreamingBody(io.BytesIO(payload), len(payload))


def test_read_latest_returns_the_document(stubbed: tuple[S3SnapshotStore, Stubber]) -> None:
    """The key is the caller's snapshot key and the body is parsed."""
    store, stubber = stubbed
    stubber.add_response(
        "get_object",
        {"Body": _body(json.dumps({"schema_version": "1"}).encode())},
        {"Bucket": BUCKET, "Key": f"users/{USER_A}/snapshots/latest.json"},
    )
    assert store.read_latest(USER_A) == {"schema_version": "1"}


def test_read_latest_missing_is_none(stubbed: tuple[S3SnapshotStore, Stubber]) -> None:
    """A missing object is None, not an error."""
    store, stubber = stubbed
    stubber.add_client_error("get_object", service_error_code="NoSuchKey", http_status_code=404)
    assert store.read_latest(USER_A) is None


def test_read_latest_other_errors_propagate(stubbed: tuple[S3SnapshotStore, Stubber]) -> None:
    """An access error is not hidden as a missing snapshot."""
    store, stubber = stubbed
    stubber.add_client_error("get_object", service_error_code="AccessDenied", http_status_code=403)
    with pytest.raises(Exception, match="AccessDenied"):
        store.read_latest(USER_A)


def test_write_latest_puts_one_json_object(stubbed: tuple[S3SnapshotStore, Stubber]) -> None:
    """The snapshot is written under the user's key as JSON."""
    store, stubber = stubbed
    stubber.add_response(
        "put_object",
        {},
        {
            "Bucket": BUCKET,
            "Key": keys.snapshot_key(USER_B),
            "Body": json.dumps({"a": 1}, sort_keys=True).encode(),
            "ContentType": "application/json",
        },
    )
    store.write_latest(USER_B, {"a": 1})


def test_download_warehouse_streams_to_the_file(
    stubbed: tuple[S3SnapshotStore, Stubber], tmp_path: Path
) -> None:
    """The warehouse bytes land at the destination, and the call says so."""
    store, stubber = stubbed
    stubber.add_response(
        "get_object",
        {"Body": _body(b"synthetic-warehouse")},
        {"Bucket": BUCKET, "Key": f"users/{USER_A}/warehouse.duckdb"},
    )
    target = tmp_path / "nested" / "oura.duckdb"
    assert store.download_warehouse(USER_A, target) is True
    assert target.read_bytes() == b"synthetic-warehouse"


def test_download_warehouse_missing_is_false(
    stubbed: tuple[S3SnapshotStore, Stubber], tmp_path: Path
) -> None:
    """A first sync has no warehouse yet."""
    store, stubber = stubbed
    stubber.add_client_error("get_object", service_error_code="NoSuchKey", http_status_code=404)
    target = tmp_path / "oura.duckdb"
    assert store.download_warehouse(USER_A, target) is False
    assert not target.exists()


def test_upload_warehouse_sends_the_file(
    stubbed: tuple[S3SnapshotStore, Stubber], tmp_path: Path
) -> None:
    """The file content is the object body, under the user's warehouse key."""
    store, stubber = stubbed
    source = tmp_path / "oura.duckdb"
    source.write_bytes(b"synthetic-warehouse")
    sent: list[tuple[str, str, bytes]] = []

    def capture(params: dict[str, Any], **_: Any) -> None:
        sent.append((params["Bucket"], params["Key"], params["Body"].read()))

    stubber.client.meta.events.register("before-parameter-build.s3.PutObject", capture)
    stubber.add_response("put_object", {})
    store.upload_warehouse(USER_A, source)
    assert sent == [(BUCKET, f"users/{USER_A}/warehouse.duckdb", b"synthetic-warehouse")]


def test_delete_all_removes_versions_and_markers_under_the_prefix(
    stubbed: tuple[S3SnapshotStore, Stubber],
) -> None:
    """Every version and every delete marker goes, and only under the user's prefix."""
    store, stubber = stubbed
    prefix = f"users/{USER_A}/"
    stubber.add_response(
        "list_object_versions",
        {
            "Versions": [
                {"Key": f"{prefix}warehouse.duckdb", "VersionId": "v1"},
                {"Key": f"{prefix}warehouse.duckdb", "VersionId": "v2"},
            ],
            "DeleteMarkers": [{"Key": f"{prefix}snapshots/latest.json", "VersionId": "m1"}],
        },
        {"Bucket": BUCKET, "Prefix": prefix},
    )
    stubber.add_response(
        "delete_objects",
        {},
        {
            "Bucket": BUCKET,
            "Delete": {
                "Objects": [
                    {"Key": f"{prefix}warehouse.duckdb", "VersionId": "v1"},
                    {"Key": f"{prefix}warehouse.duckdb", "VersionId": "v2"},
                    {"Key": f"{prefix}snapshots/latest.json", "VersionId": "m1"},
                ],
                "Quiet": True,
            },
        },
    )
    stubber.add_response("list_object_versions", {}, {"Bucket": BUCKET, "Prefix": prefix})
    assert store.delete_all(USER_A) == 3


def test_delete_all_with_nothing_stored_is_zero(
    stubbed: tuple[S3SnapshotStore, Stubber],
) -> None:
    """Deleting twice is safe."""
    store, stubber = stubbed
    stubber.add_response(
        "list_object_versions", {}, {"Bucket": BUCKET, "Prefix": f"users/{USER_B}/"}
    )
    assert store.delete_all(USER_B) == 0


def test_delete_all_fails_loudly_when_s3_reports_an_error(
    stubbed: tuple[S3SnapshotStore, Stubber],
) -> None:
    """A partial delete must not look like success."""
    store, stubber = stubbed
    prefix = f"users/{USER_A}/"
    stubber.add_response(
        "list_object_versions",
        {"Versions": [{"Key": f"{prefix}x", "VersionId": "v1"}]},
        {"Bucket": BUCKET, "Prefix": prefix},
    )
    stubber.add_response(
        "delete_objects",
        {"Errors": [{"Key": f"{prefix}x", "VersionId": "v1", "Code": "InternalError"}]},
    )
    with pytest.raises(RuntimeError, match="did not delete"):
        store.delete_all(USER_A)
