"""The Secrets Manager and Cognito adapters against botocore stubbers."""

from __future__ import annotations

import json
from collections.abc import Iterator

import pytest
from botocore.stub import Stubber
from tests.backend import aws_support
from tests.backend.backend_support import USER_A, USER_B

from oura_lab.auth import TokenSet
from oura_lab.backend.aws.cognito import CognitoAccountDirectory
from oura_lab.backend.aws.secrets_vault import (
    SecretsManagerAppCredentials,
    SecretsManagerTokenVault,
)
from oura_lab.config import ConfigError

PREFIX = "oura-lab/dev"
TAGS = {"project": "oura-lab", "env": "dev"}
TOKENS = TokenSet("synthetic-access", "synthetic-refresh", 1_800_003_600)
STORED = json.dumps(
    {
        "access_token": "synthetic-access",
        "refresh_token": "synthetic-refresh",
        "expires_at": 1_800_003_600,
        "token_type": "Bearer",
    }
)


@pytest.fixture
def secrets() -> Iterator[tuple[SecretsManagerTokenVault, Stubber]]:
    client = aws_support.secretsmanager()
    with Stubber(client) as stubber:
        yield SecretsManagerTokenVault(client, PREFIX, TAGS), stubber
        stubber.assert_no_pending_responses()


def test_read_returns_the_stored_pair(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """The secret of the caller, named from the sub, holds the pair as JSON."""
    vault, stubber = secrets
    stubber.add_response(
        "get_secret_value",
        {"SecretString": STORED},
        {"SecretId": f"{PREFIX}/users/{USER_A}/oura-tokens"},
    )
    assert vault.read(USER_A) == TOKENS


def test_each_user_has_their_own_secret_name(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """Two users never share a secret id."""
    vault, stubber = secrets
    stubber.add_client_error("get_secret_value", service_error_code="ResourceNotFoundException")
    stubber.add_response(
        "get_secret_value",
        {"SecretString": STORED},
        {"SecretId": f"{PREFIX}/users/{USER_B}/oura-tokens"},
    )
    assert vault.read(USER_A) is None
    assert vault.read(USER_B) == TOKENS


def test_read_treats_a_secret_scheduled_for_deletion_as_absent(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """Secrets Manager refuses to read it, and the user has no usable pair."""
    vault, stubber = secrets
    stubber.add_client_error("get_secret_value", service_error_code="InvalidRequestException")
    assert vault.read(USER_A) is None


def test_read_rejects_a_secret_without_a_refresh_token(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """A missing value is an error, never an empty string."""
    vault, stubber = secrets
    stubber.add_response(
        "get_secret_value",
        {"SecretString": json.dumps({"access_token": "a", "expires_at": 1})},
    )
    with pytest.raises(ValueError, match="missing a field"):
        vault.read(USER_A)


def test_write_updates_an_existing_secret(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """The common case is one put_secret_value call."""
    vault, stubber = secrets
    stubber.add_response(
        "put_secret_value",
        {},
        {"SecretId": f"{PREFIX}/users/{USER_A}/oura-tokens", "SecretString": STORED},
    )
    vault.write(USER_A, TOKENS)


def test_write_creates_the_secret_with_tags_on_first_use(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """The first write creates the secret and tags it with the project and environment."""
    vault, stubber = secrets
    stubber.add_client_error("put_secret_value", service_error_code="ResourceNotFoundException")
    stubber.add_response(
        "create_secret",
        {},
        {
            "Name": f"{PREFIX}/users/{USER_A}/oura-tokens",
            "SecretString": STORED,
            "Tags": [{"Key": "project", "Value": "oura-lab"}, {"Key": "env", "Value": "dev"}],
        },
    )
    vault.write(USER_A, TOKENS)


def test_delete_has_no_recovery_window(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """ADR 0013: the pair is deleted at once, and a missing secret is not an error."""
    vault, stubber = secrets
    stubber.add_response(
        "delete_secret",
        {},
        {
            "SecretId": f"{PREFIX}/users/{USER_A}/oura-tokens",
            "ForceDeleteWithoutRecovery": True,
        },
    )
    vault.delete(USER_A)
    stubber.add_client_error("delete_secret", service_error_code="ResourceNotFoundException")
    vault.delete(USER_B)


def test_delete_propagates_other_errors(
    secrets: tuple[SecretsManagerTokenVault, Stubber],
) -> None:
    """A failed delete must not look like a deleted secret."""
    vault, stubber = secrets
    stubber.add_client_error("delete_secret", service_error_code="AccessDeniedException")
    with pytest.raises(Exception, match="AccessDenied"):
        vault.delete(USER_A)


def test_app_credentials_parse_the_secret() -> None:
    """The app secret is JSON with a client id and a client secret."""
    client = aws_support.secretsmanager()
    with Stubber(client) as stubber:
        stubber.add_response(
            "get_secret_value",
            {"SecretString": json.dumps({"client_id": "id-1", "client_secret": "shh-1"})},
            {"SecretId": f"{PREFIX}/oura-app"},
        )
        credentials = SecretsManagerAppCredentials(client, PREFIX).read()
    assert (credentials.client_id, credentials.client_secret) == ("id-1", "shh-1")
    assert "shh-1" not in repr(credentials)


@pytest.mark.parametrize(
    "payload",
    [
        "not json",
        json.dumps(["list"]),
        json.dumps({"client_id": "id-1"}),
        json.dumps({"client_id": "", "client_secret": "x"}),
    ],
)
def test_app_credentials_reject_a_bad_secret(payload: str) -> None:
    """A missing or empty value is a configuration error."""
    client = aws_support.secretsmanager()
    with Stubber(client) as stubber:
        stubber.add_response("get_secret_value", {"SecretString": payload})
        with pytest.raises(ConfigError):
            SecretsManagerAppCredentials(client, PREFIX).read()


def test_cognito_delete_targets_the_pool_and_the_sub() -> None:
    """The caller's account is deleted, and an account already gone is not an error."""
    client = aws_support.cognito()
    directory = CognitoAccountDirectory(client, "synthetic-pool")
    with Stubber(client) as stubber:
        stubber.add_response(
            "admin_delete_user", {}, {"UserPoolId": "synthetic-pool", "Username": USER_A}
        )
        directory.delete_user(USER_A)
        stubber.add_client_error("admin_delete_user", service_error_code="UserNotFoundException")
        directory.delete_user(USER_B)
        stubber.add_client_error("admin_delete_user", service_error_code="NotAuthorizedException")
        with pytest.raises(Exception, match="NotAuthorized"):
            directory.delete_user(USER_A)
        stubber.assert_no_pending_responses()
