"""Lambda entrypoint for ``oura-connect``."""

from __future__ import annotations

import functools

from oura_lab import __version__
from oura_lab.backend.aws import wiring
from oura_lab.backend.aws.dynamodb_table import DynamoUserTable
from oura_lab.backend.aws.secrets_vault import (
    SecretsManagerAppCredentials,
    SecretsManagerTokenVault,
)
from oura_lab.backend.identity import Event
from oura_lab.backend.oura_connect import ConnectDeps, handler
from oura_lab.backend.oura_oauth import HttpOuraOAuth
from oura_lab.backend.responses import Response
from oura_lab.backend.system import SystemClock, SystemRandom
from oura_lab.http import HttpClient


@functools.cache
def _deps() -> ConnectDeps:
    runtime = wiring.load_runtime_settings()
    backend = runtime.backend
    secrets = wiring.secrets_client()
    clock = SystemClock()
    return ConnectDeps(
        table=DynamoUserTable(wiring.dynamodb_client(), runtime.table_name),
        vault=SecretsManagerTokenVault(
            secrets, backend.env_prefix, wiring.resource_tags(runtime.env_name)
        ),
        credentials=SecretsManagerAppCredentials(secrets, backend.env_prefix),
        oura=HttpOuraOAuth(
            backend.oura_oauth_config(),
            HttpClient(user_agent=f"oura-lab/{__version__}"),
            clock,
        ),
        clock=clock,
        random=SystemRandom(),
        consent_text_version=backend.consent_text_version,
        oura_scopes=backend.oura_scopes,
        app_return_uri=backend.app_return_uri,
        state_ttl_seconds=backend.state_ttl_seconds,
        log=wiring.log_config(backend),
    )


def lambda_handler(event: Event, context: object) -> Response:
    """Serve one API Gateway request, including the Oura callback."""
    return handler(event, _deps())
