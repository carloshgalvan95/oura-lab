"""Storage keys derived from the caller's ``sub``.

Every user-scoped builder takes a ``Sub`` from ``identity``, so a raw string
cannot reach a key by accident.
"""

from __future__ import annotations

import re

from oura_lab.backend.identity import Sub

PROFILE_SK = "PROFILE"
CONSENT_SK = "CONSENT"
LEASE_SK = "LEASE"
OAUTH_STATE_SK = "STATE"

_STATE_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,128}")
_PREFIX_PATTERN = re.compile(r"[a-z0-9-]+(/[a-z0-9-]+)*")


def user_prefix(sub: Sub) -> str:
    """Return the object prefix that holds everything stored for ``sub``."""
    return f"users/{sub}/"


def warehouse_key(sub: Sub) -> str:
    """Return the object key of the user's DuckDB warehouse."""
    return f"{user_prefix(sub)}warehouse.duckdb"


def snapshot_key(sub: Sub) -> str:
    """Return the object key of the user's latest snapshot."""
    return f"{user_prefix(sub)}snapshots/latest.json"


def user_pk(sub: Sub) -> str:
    """Return the table partition key of the user's items."""
    return f"USER#{sub}"


def is_valid_state(state: str) -> bool:
    """Return True when ``state`` has the shape of a generated OAuth state."""
    return _STATE_PATTERN.fullmatch(state) is not None


def oauth_state_pk(state: str) -> str:
    """Return the table partition key of an OAuth state item.

    Args:
        state: The random state value.

    Returns:
        The partition key.

    Raises:
        ValueError: When ``state`` does not have the generated shape.
    """
    if not is_valid_state(state):
        raise ValueError("state has an invalid shape")
    return f"OAUTH#{state}"


def token_secret_name(env_prefix: str, sub: Sub) -> str:
    """Return the secret name of the user's Oura token pair.

    Args:
        env_prefix: Lowercase environment prefix such as ``oura-lab/dev``.
        sub: The caller's subject.

    Returns:
        The secret name under the environment prefix.

    Raises:
        ValueError: When the prefix is not lowercase path segments.
    """
    return f"{_checked_prefix(env_prefix)}/users/{sub}/oura-tokens"


def app_credentials_secret_name(env_prefix: str) -> str:
    """Return the secret name of the Oura app client id and secret.

    Args:
        env_prefix: Lowercase environment prefix such as ``oura-lab/dev``.

    Returns:
        The secret name under the environment prefix.

    Raises:
        ValueError: When the prefix is not lowercase path segments.
    """
    return f"{_checked_prefix(env_prefix)}/oura-app"


def _checked_prefix(env_prefix: str) -> str:
    if _PREFIX_PATTERN.fullmatch(env_prefix) is None:
        raise ValueError("environment prefix must be lowercase path segments")
    return env_prefix
