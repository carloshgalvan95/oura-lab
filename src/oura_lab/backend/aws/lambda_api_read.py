"""Lambda entrypoint for ``api-read``.

It builds no token vault and no app credentials, and it needs no secret
permission. It must not import ``duckdb``, which the zip package does not carry.
"""

from __future__ import annotations

import functools

from oura_lab.backend.api_read import ApiReadDeps, handler
from oura_lab.backend.aws import wiring
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.aws.s3_store import S3SnapshotStore
from oura_lab.backend.identity import Event
from oura_lab.backend.responses import Response
from oura_lab.backend.system import SystemClock


@functools.cache
def _deps() -> ApiReadDeps:
    runtime = wiring.load_runtime_settings()
    return ApiReadDeps(
        snapshots=S3SnapshotStore(wiring.s3_client(), wiring.required_env(wiring.BUCKET_NAME_VAR)),
        table=DynamoUserTable(wiring.dynamodb_client(), runtime.table_name),
        clock=SystemClock(),
        consent_text_version=runtime.backend.consent_text_version,
        log=wiring.log_config(runtime.backend),
    )


def lambda_handler(event: Event, context: object) -> Response:
    """Serve one API Gateway request."""
    return handler(event, _deps())
