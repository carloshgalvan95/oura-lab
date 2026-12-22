"""Backend settings read from environment variables.

Values such as the callback and the app return URI are private deployment
configuration. This module has no default for them and the repository holds
only synthetic placeholders in tests.
"""

from __future__ import annotations

import os
import urllib.parse
from collections.abc import Mapping
from dataclasses import dataclass, field

from oura_lab.backend import keys
from oura_lab.backend.oura_oauth import OuraOAuthConfig
from oura_lab.config import ConfigError

DEFAULT_STATE_TTL_SECONDS = 600
DEFAULT_LEASE_TTL_SECONDS = 360


@dataclass(frozen=True)
class BackendSettings:
    """Settings shared by the backend handlers and the sync job."""

    env_prefix: str
    consent_text_version: str
    log_salt: str = field(repr=False)
    app_return_uri: str
    oura_redirect_uri: str
    oura_scopes: tuple[str, ...]
    state_ttl_seconds: int = DEFAULT_STATE_TTL_SECONDS
    lease_ttl_seconds: int = DEFAULT_LEASE_TTL_SECONDS

    def oura_oauth_config(self) -> OuraOAuthConfig:
        """Return the Oura endpoints, callback, and scopes."""
        return OuraOAuthConfig(redirect_uri=self.oura_redirect_uri, scopes=self.oura_scopes)


def load_backend_settings(environ: Mapping[str, str] | None = None) -> BackendSettings:
    """Load the backend settings.

    Args:
        environ: A mapping to read instead of the process environment.

    Returns:
        The parsed settings.

    Raises:
        ConfigError: When a variable is missing or a value is invalid.
    """
    env = os.environ if environ is None else environ
    env_prefix = _required(env, "OURA_LAB_ENV_PREFIX")
    try:
        keys.app_credentials_secret_name(env_prefix)
    except ValueError:
        raise ConfigError("OURA_LAB_ENV_PREFIX must be lowercase path segments") from None
    app_return_uri = _required(env, "OURA_LAB_APP_RETURN_URI")
    parts = urllib.parse.urlsplit(app_return_uri)
    if parts.scheme == "" or parts.query != "" or parts.fragment != "":
        raise ConfigError("OURA_LAB_APP_RETURN_URI must have a scheme and no query or fragment")
    scopes = tuple(_required(env, "OURA_LAB_OURA_SCOPES").split())
    return BackendSettings(
        env_prefix=env_prefix,
        consent_text_version=_required(env, "OURA_LAB_CONSENT_VERSION"),
        log_salt=_required(env, "OURA_LAB_LOG_SALT"),
        app_return_uri=app_return_uri,
        oura_redirect_uri=_required(env, "OURA_LAB_OURA_REDIRECT_URI"),
        oura_scopes=scopes,
        state_ttl_seconds=_seconds(env, "OURA_LAB_STATE_TTL_SECONDS", DEFAULT_STATE_TTL_SECONDS),
        lease_ttl_seconds=_seconds(env, "OURA_LAB_LEASE_TTL_SECONDS", DEFAULT_LEASE_TTL_SECONDS),
    )


def _required(env: Mapping[str, str], name: str) -> str:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        raise ConfigError(f"{name} is required")
    return raw.strip()


def _seconds(env: Mapping[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        return default
    text = raw.strip()
    if not text.isdecimal() or int(text) < 1:
        raise ConfigError(f"{name} must be a positive integer")
    return int(text)
