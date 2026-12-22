"""Lambda entrypoint for ``sync``, the container image function."""

from __future__ import annotations

import functools
from pathlib import Path

from oura_lab.backend.aws import wiring
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.aws.s3_store import S3SnapshotStore
from oura_lab.backend.aws.secrets_vault import (
    SecretsManagerAppCredentials,
    SecretsManagerTokenVault,
)
from oura_lab.backend.identity import Event
from oura_lab.backend.sync_job import FixtureSnapshotBuilder, SyncDeps, SyncResult, handler
from oura_lab.backend.system import SystemClock, SystemRandom

SCRATCH_ROOT = Path("/tmp")


@functools.cache
def _deps() -> SyncDeps:
    runtime = wiring.load_runtime_settings()
    backend = runtime.backend
    secrets = wiring.secrets_client()
    return SyncDeps(
        snapshots=S3SnapshotStore(wiring.s3_client(), wiring.required_env(wiring.BUCKET_NAME_VAR)),
        table=DynamoUserTable(wiring.dynamodb_client(), runtime.table_name),
        vault=SecretsManagerTokenVault(
            secrets, backend.env_prefix, wiring.resource_tags(runtime.env_name)
        ),
        credentials=SecretsManagerAppCredentials(secrets, backend.env_prefix),
        builder=FixtureSnapshotBuilder(Path(wiring.required_env(wiring.SNAPSHOT_FIXTURE_VAR))),
        clock=SystemClock(),
        random=SystemRandom(),
        consent_text_version=backend.consent_text_version,
        lease_ttl_seconds=backend.lease_ttl_seconds,
        log=wiring.log_config(backend),
        scratch_root=SCRATCH_ROOT,
    )


def lambda_handler(event: Event, context: object) -> SyncResult:
    """Sync the one user named in the scheduler payload."""
    return handler(event, _deps())
