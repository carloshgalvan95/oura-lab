"""``TokenVault`` and ``AppCredentials`` over AWS Secrets Manager.

Secret names come from ``keys`` and sit under the environment prefix. A token
pair is one secret per user. Deleting it uses ``ForceDeleteWithoutRecovery``,
so no recovery window remains (ADR 0013).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import TYPE_CHECKING

from botocore.exceptions import ClientError

from oura_lab.auth import TokenSet
from oura_lab.backend import keys
from oura_lab.backend.aws.errors import error_code
from oura_lab.backend.identity import Sub
from oura_lab.backend.ports import OuraAppCredentials
from oura_lab.config import ConfigError

if TYPE_CHECKING:
    from types_boto3_secretsmanager import SecretsManagerClient
    from types_boto3_secretsmanager.type_defs import TagTypeDef

_GONE = frozenset({"ResourceNotFoundException"})
# A secret already scheduled for deletion cannot be read and counts as absent.
_UNREADABLE = frozenset({"ResourceNotFoundException", "InvalidRequestException"})


class SecretsManagerTokenVault:
    """One secret per user holding the Oura token pair as JSON."""

    def __init__(
        self,
        client: SecretsManagerClient,
        env_prefix: str,
        tags: Mapping[str, str] | None = None,
    ) -> None:
        self._client = client
        self._env_prefix = env_prefix
        self._tags: list[TagTypeDef] = [
            {"Key": key, "Value": value} for key, value in (tags or {}).items()
        ]

    def read(self, sub: Sub) -> TokenSet | None:
        """Return the stored pair, or None."""
        try:
            response = self._client.get_secret_value(SecretId=self._name(sub))
        except ClientError as error:
            if error_code(error) in _UNREADABLE:
                return None
            raise
        return _tokens_from_json(response.get("SecretString", ""))

    def write(self, sub: Sub, tokens: TokenSet) -> None:
        """Replace the stored pair, creating the secret on the first write."""
        name = self._name(sub)
        payload = json.dumps(
            {
                "access_token": tokens.access_token,
                "refresh_token": tokens.refresh_token,
                "expires_at": tokens.expires_at,
                "token_type": tokens.token_type,
            }
        )
        try:
            self._client.put_secret_value(SecretId=name, SecretString=payload)
        except ClientError as error:
            if error_code(error) not in _GONE:
                raise
            self._client.create_secret(Name=name, SecretString=payload, Tags=self._tags)

    def delete(self, sub: Sub) -> None:
        """Delete the pair with no recovery window. Does nothing when absent."""
        try:
            self._client.delete_secret(SecretId=self._name(sub), ForceDeleteWithoutRecovery=True)
        except ClientError as error:
            if error_code(error) not in _GONE:
                raise

    def _name(self, sub: Sub) -> str:
        return keys.token_secret_name(self._env_prefix, sub)


class SecretsManagerAppCredentials:
    """The Oura client id and secret, stored as one JSON secret."""

    def __init__(self, client: SecretsManagerClient, env_prefix: str) -> None:
        self._client = client
        self._name = keys.app_credentials_secret_name(env_prefix)

    def read(self) -> OuraAppCredentials:
        """Return the app credentials.

        Raises:
            ConfigError: When the secret does not hold a client id and a secret.
        """
        response = self._client.get_secret_value(SecretId=self._name)
        try:
            parsed: object = json.loads(response.get("SecretString", ""))
        except json.JSONDecodeError:
            raise ConfigError("the app credential secret is not valid JSON") from None
        client_id = parsed.get("client_id") if isinstance(parsed, dict) else None
        client_secret = parsed.get("client_secret") if isinstance(parsed, dict) else None
        if not isinstance(client_id, str) or not isinstance(client_secret, str):
            raise ConfigError("the app credential secret needs client_id and client_secret")
        if client_id == "" or client_secret == "":
            raise ConfigError("the app credential secret has an empty value")
        return OuraAppCredentials(client_id=client_id, client_secret=client_secret)


def _tokens_from_json(text: str) -> TokenSet:
    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("the token secret is not valid JSON") from None
    if not isinstance(parsed, dict):
        raise ValueError("the token secret is not a JSON object")
    access, refresh = parsed.get("access_token"), parsed.get("refresh_token")
    expires_at, token_type = parsed.get("expires_at"), parsed.get("token_type", "Bearer")
    if (
        not isinstance(access, str)
        or not isinstance(refresh, str)
        or isinstance(expires_at, bool)
        or not isinstance(expires_at, int)
        or not isinstance(token_type, str)
    ):
        raise ValueError("the token secret is missing a field")
    return TokenSet(
        access_token=access, refresh_token=refresh, expires_at=expires_at, token_type=token_type
    )
