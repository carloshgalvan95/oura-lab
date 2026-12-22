"""Lambda entrypoint for ``sync``, the container image function."""

from __future__ import annotations

import functools
import os
from collections.abc import Mapping
from pathlib import Path

from oura_lab.backend.aws import wiring
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.aws.s3_store import S3SnapshotStore
from oura_lab.backend.aws.secrets_vault import (
    SecretsManagerAppCredentials,
    SecretsManagerTokenVault,
)
from oura_lab.backend.identity import Event
from oura_lab.backend.ports import Clock, SnapshotBuilder
from oura_lab.backend.snapshot_builder import WarehouseSnapshotBuilder
from oura_lab.backend.sync_job import FixtureSnapshotBuilder, SyncDeps, SyncResult, handler
from oura_lab.backend.system import SystemClock, SystemRandom
from oura_lab.config import ConfigError

SCRATCH_ROOT = Path("/tmp")
WAREHOUSE_BUILDER = "warehouse"
FIXTURE_BUILDER = "fixture"


def snapshot_builder(clock: Clock, environ: Mapping[str, str] | None = None) -> SnapshotBuilder:
    """Return the snapshot builder the environment selects.

    The warehouse builder is the default. ``OURA_LAB_SNAPSHOT_BUILDER=fixture``
    opts in to the committed synthetic snapshot named by
    ``OURA_LAB_SNAPSHOT_FIXTURE``, for tests of the deployed wiring only.

    Raises:
        ConfigError: When the selector is unknown, or the fixture is selected
            without a path.
    """
    env = os.environ if environ is None else environ
    choice = env.get(wiring.SNAPSHOT_BUILDER_VAR, "").strip().lower() or WAREHOUSE_BUILDER
    if choice == WAREHOUSE_BUILDER:
        return WarehouseSnapshotBuilder(clock)
    if choice == FIXTURE_BUILDER:
        return FixtureSnapshotBuilder(Path(wiring.required_env(wiring.SNAPSHOT_FIXTURE_VAR, env)))
    raise ConfigError(
        f"{wiring.SNAPSHOT_BUILDER_VAR} must be {WAREHOUSE_BUILDER} or {FIXTURE_BUILDER}"
    )


@functools.cache
def _deps() -> SyncDeps:
    runtime = wiring.load_runtime_settings()
    backend = runtime.backend
    secrets = wiring.secrets_client()
    clock = SystemClock()
    return SyncDeps(
        snapshots=S3SnapshotStore(wiring.s3_client(), wiring.required_env(wiring.BUCKET_NAME_VAR)),
        table=DynamoUserTable(wiring.dynamodb_client(), runtime.table_name),
        vault=SecretsManagerTokenVault(
            secrets, backend.env_prefix, wiring.resource_tags(runtime.env_name)
        ),
        credentials=SecretsManagerAppCredentials(secrets, backend.env_prefix),
        builder=snapshot_builder(clock),
        clock=clock,
        random=SystemRandom(),
        consent_text_version=backend.consent_text_version,
        lease_ttl_seconds=backend.lease_ttl_seconds,
        log=wiring.log_config(backend),
        scratch_root=SCRATCH_ROOT,
    )


def lambda_handler(event: Event, context: object) -> SyncResult:
    """Sync the one user named in the scheduler payload."""
    return handler(event, _deps())
