"""Lambda entrypoint for ``me-delete``."""

from __future__ import annotations

import functools

from oura_lab import __version__
from oura_lab.backend.aws import wiring
from oura_lab.backend.aws.cognito import CognitoAccountDirectory
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.aws.s3_store import S3SnapshotStore
from oura_lab.backend.aws.secrets_vault import SecretsManagerTokenVault
from oura_lab.backend.identity import Event
from oura_lab.backend.me_delete import MeDeleteDeps, handler
from oura_lab.backend.oura_oauth import HttpOuraOAuth
from oura_lab.backend.responses import Response
from oura_lab.backend.system import SystemClock
from oura_lab.http import HttpClient


@functools.cache
def _deps() -> MeDeleteDeps:
    runtime = wiring.load_runtime_settings()
    backend = runtime.backend
    clock = SystemClock()
    return MeDeleteDeps(
        snapshots=S3SnapshotStore(wiring.s3_client(), wiring.required_env(wiring.BUCKET_NAME_VAR)),
        table=DynamoUserTable(wiring.dynamodb_client(), runtime.table_name),
        vault=SecretsManagerTokenVault(
            wiring.secrets_client(), backend.env_prefix, wiring.resource_tags(runtime.env_name)
        ),
        oura=HttpOuraOAuth(
            backend.oura_oauth_config(),
            HttpClient(user_agent=f"oura-lab/{__version__}"),
            clock,
        ),
        accounts=CognitoAccountDirectory(
            wiring.cognito_client(), wiring.required_env(wiring.USER_POOL_ID_VAR)
        ),
        clock=clock,
        log=wiring.log_config(backend),
    )


def lambda_handler(event: Event, context: object) -> Response:
    """Serve one API Gateway request."""
    return handler(event, _deps())
