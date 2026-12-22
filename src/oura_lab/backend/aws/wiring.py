"""Shared setup for the Lambda entrypoints: environment, log sink, and clients.

Each entrypoint reads only the variables it needs. A missing variable raises
``ConfigError`` on the first invocation, before any request is served.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config

from oura_lab.backend.logs import LogConfig
from oura_lab.backend.settings import BackendSettings, load_backend_settings
from oura_lab.config import ConfigError

if TYPE_CHECKING:
    from types_boto3_cognito_idp import CognitoIdentityProviderClient
    from types_boto3_dynamodb import DynamoDBClient
    from types_boto3_s3 import S3Client
    from types_boto3_secretsmanager import SecretsManagerClient

TABLE_NAME_VAR = "OURA_LAB_TABLE_NAME"
BUCKET_NAME_VAR = "OURA_LAB_BUCKET_NAME"
USER_POOL_ID_VAR = "OURA_LAB_USER_POOL_ID"
ENV_NAME_VAR = "OURA_LAB_ENV_NAME"
SNAPSHOT_BUILDER_VAR = "OURA_LAB_SNAPSHOT_BUILDER"
SNAPSHOT_FIXTURE_VAR = "OURA_LAB_SNAPSHOT_FIXTURE"

_CLIENT_CONFIG = Config(retries={"mode": "standard", "max_attempts": 3})


@dataclass(frozen=True)
class RuntimeSettings:
    """The backend settings and the names of the deployed resources."""

    backend: BackendSettings
    table_name: str
    env_name: str


def required_env(name: str, environ: Mapping[str, str] | None = None) -> str:
    """Return an environment variable that must be set.

    Raises:
        ConfigError: When the variable is missing or blank.
    """
    env = os.environ if environ is None else environ
    value = env.get(name, "").strip()
    if value == "":
        raise ConfigError(f"{name} is required")
    return value


def load_runtime_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """Load the backend settings and the table and environment names."""
    return RuntimeSettings(
        backend=load_backend_settings(environ),
        table_name=required_env(TABLE_NAME_VAR, environ),
        env_name=required_env(ENV_NAME_VAR, environ),
    )


def stdout_line(line: str) -> None:
    """Write one log line to standard output, which Lambda sends to CloudWatch."""
    print(line, flush=True)


def log_config(settings: BackendSettings) -> LogConfig:
    """Return the log configuration that writes to standard output."""
    return LogConfig(salt=settings.log_salt, emit=stdout_line)


def resource_tags(env_name: str) -> dict[str, str]:
    """Return the tags every created resource carries."""
    return {"project": "oura-lab", "env": env_name}


def s3_client() -> S3Client:
    """Return an S3 client with standard retries. Tests replace this function."""
    return boto3.client("s3", config=_CLIENT_CONFIG)


def dynamodb_client() -> DynamoDBClient:
    """Return a DynamoDB client with standard retries. Tests replace this function."""
    return boto3.client("dynamodb", config=_CLIENT_CONFIG)


def secrets_client() -> SecretsManagerClient:
    """Return a Secrets Manager client with standard retries. Tests replace this function."""
    return boto3.client("secretsmanager", config=_CLIENT_CONFIG)


def cognito_client() -> CognitoIdentityProviderClient:
    """Return a Cognito client with standard retries. Tests replace this function."""
    return boto3.client("cognito-idp", config=_CLIENT_CONFIG)
