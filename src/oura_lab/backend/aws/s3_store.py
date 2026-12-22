"""``SnapshotStore`` over one private S3 bucket with versioning."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from oura_lab.backend import keys
from oura_lab.backend.aws.errors import error_code
from oura_lab.backend.identity import Sub

if TYPE_CHECKING:
    from types_boto3_s3 import S3Client
    from types_boto3_s3.type_defs import ObjectIdentifierTypeDef

CHUNK_BYTES = 1024 * 1024
DELETE_BATCH = 1000
_MISSING = frozenset({"NoSuchKey", "404", "NotFound"})


class S3SnapshotStore:
    """Per-user objects under ``users/{sub}/``."""

    def __init__(self, client: S3Client, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    def read_latest(self, sub: Sub) -> dict[str, object] | None:
        """Return the latest snapshot, or None when there is none."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=keys.snapshot_key(sub))
        except ClientError as error:
            if error_code(error) in _MISSING:
                return None
            raise
        parsed: object = json.loads(response["Body"].read())
        if not isinstance(parsed, dict):
            raise ValueError("snapshot object is not a JSON object")
        return {str(key): value for key, value in parsed.items()}

    def write_latest(self, sub: Sub, snapshot: Mapping[str, object]) -> None:
        """Replace the latest snapshot."""
        self._client.put_object(
            Bucket=self._bucket,
            Key=keys.snapshot_key(sub),
            Body=json.dumps(snapshot, sort_keys=True).encode("utf-8"),
            ContentType="application/json",
        )

    def download_warehouse(self, sub: Sub, destination: Path) -> bool:
        """Copy the warehouse to ``destination``. Return False when none exists."""
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=keys.warehouse_key(sub))
        except ClientError as error:
            if error_code(error) in _MISSING:
                return False
            raise
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("wb") as handle:
            for chunk in response["Body"].iter_chunks(CHUNK_BYTES):
                handle.write(chunk)
        return True

    def upload_warehouse(self, sub: Sub, source: Path) -> None:
        """Replace the warehouse with the file at ``source``."""
        with source.open("rb") as handle:
            self._client.put_object(
                Bucket=self._bucket,
                Key=keys.warehouse_key(sub),
                Body=handle,
                ContentType="application/octet-stream",
            )

    def delete_all(self, sub: Sub) -> int:
        """Delete every object, version, and delete marker under the user prefix.

        The prefix ends with a slash, so another user's prefix never matches.

        Returns:
            The number of deleted versions and delete markers.

        Raises:
            RuntimeError: When S3 reports a failed deletion.
        """
        prefix = keys.user_prefix(sub)
        deleted = 0
        while True:
            listing = self._client.list_object_versions(Bucket=self._bucket, Prefix=prefix)
            doomed: list[ObjectIdentifierTypeDef] = [
                {"Key": item["Key"], "VersionId": item["VersionId"]}
                for item in [*listing.get("Versions", []), *listing.get("DeleteMarkers", [])]
                if "Key" in item and "VersionId" in item
            ]
            if not doomed:
                return deleted
            for start in range(0, len(doomed), DELETE_BATCH):
                batch = doomed[start : start + DELETE_BATCH]
                result = self._client.delete_objects(
                    Bucket=self._bucket, Delete={"Objects": batch, "Quiet": True}
                )
                if result.get("Errors"):
                    raise RuntimeError("S3 did not delete every object version")
                deleted += len(batch)
