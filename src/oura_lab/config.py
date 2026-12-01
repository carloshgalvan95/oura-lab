"""Typed settings loaded from the process environment.

Nothing in this module has a personal default or a real path. Secrets and the
data directory come only from environment variables.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from oura_lab import __version__

# Token URL from the Oura API v2 OpenAPI document openapi-1.43.json
# (OpenAPI 3.1.0, info.version 2.0).
API_BASE_URL = "https://api.ouraring.com"
TOKEN_URL = "https://api.ouraring.com/oauth/token"

DEFAULT_TIMEZONE = "UTC"
DEFAULT_OVERLAP_DAYS = 3
DATABASE_FILENAME = "oura.duckdb"
TOKEN_FILENAME = "tokens.json"
LOCK_FILENAME = "sync.lock"

_TRUE_VALUES = frozenset({"1", "true", "yes", "on"})
_FALSE_VALUES = frozenset({"0", "false", "no", "off"})


class ConfigError(Exception):
    """Raised when a required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    """Settings for one sync process.

    The client id and the client secret are omitted from ``repr``.
    """

    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    data_dir: Path
    timezone: ZoneInfo
    overlap_days: int
    user_agent: str
    include_personal_info: bool
    api_base_url: str = API_BASE_URL
    token_url: str = TOKEN_URL

    @property
    def database_path(self) -> Path:
        """Return the DuckDB path inside the data directory."""
        return self.data_dir / DATABASE_FILENAME

    @property
    def token_path(self) -> Path:
        """Return the token file path inside the data directory."""
        return self.data_dir / TOKEN_FILENAME

    @property
    def lock_path(self) -> Path:
        """Return the process lock path inside the data directory."""
        return self.data_dir / LOCK_FILENAME


def load_data_location(environ: Mapping[str, str] | None = None) -> tuple[Path, ZoneInfo]:
    """Return the warehouse path and timezone without reading secrets.

    The path is ``oura.duckdb`` inside ``OURA_DATA_DIR``, the same file
    ``Settings.database_path`` names. The client id and the client secret
    are not read.

    Args:
        environ: A mapping to read instead of the process environment.

    Returns:
        The database path and the configured timezone.

    Raises:
        ConfigError: When ``OURA_DATA_DIR`` is missing or the timezone is invalid.
    """
    env = os.environ if environ is None else environ
    data_dir = Path(_required(env, "OURA_DATA_DIR"))
    return data_dir / DATABASE_FILENAME, _timezone(env.get("OURA_TIMEZONE"))


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Load settings from the environment.

    Args:
        environ: A mapping to read instead of the process environment.

    Returns:
        The parsed settings.

    Raises:
        ConfigError: When a required variable is missing or a value is invalid.
    """
    env = os.environ if environ is None else environ
    return Settings(
        client_id=_required(env, "OURA_CLIENT_ID"),
        client_secret=_required(env, "OURA_CLIENT_SECRET"),
        data_dir=Path(_required(env, "OURA_DATA_DIR")),
        timezone=_timezone(env.get("OURA_TIMEZONE")),
        overlap_days=_positive_int(env.get("OURA_OVERLAP_DAYS"), DEFAULT_OVERLAP_DAYS),
        user_agent=_user_agent(env.get("OURA_USER_AGENT")),
        include_personal_info=_flag(env.get("OURA_INCLUDE_PERSONAL_INFO")),
    )


def _required(env: Mapping[str, str], name: str) -> str:
    raw = env.get(name)
    if raw is None or raw.strip() == "":
        raise ConfigError(f"{name} is required")
    return raw.strip()


def _positive_int(raw: str | None, default: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    text = raw.strip()
    if not text.isdecimal():
        raise ConfigError("OURA_OVERLAP_DAYS must be a positive integer")
    value = int(text)
    if value < 1:
        raise ConfigError("OURA_OVERLAP_DAYS must be a positive integer")
    return value


def _timezone(raw: str | None) -> ZoneInfo:
    name = DEFAULT_TIMEZONE if raw is None or raw.strip() == "" else raw.strip()
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        raise ConfigError("OURA_TIMEZONE is not a valid timezone") from None


def _user_agent(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return f"oura-lab/{__version__}"
    value = raw.strip()
    if "\n" in value or "\r" in value:
        raise ConfigError("OURA_USER_AGENT must be a single line")
    return value


def _flag(raw: str | None) -> bool:
    if raw is None or raw.strip() == "":
        return False
    value = raw.strip().casefold()
    if value in _TRUE_VALUES:
        return True
    if value in _FALSE_VALUES:
        return False
    raise ConfigError("OURA_INCLUDE_PERSONAL_INFO must be true or false")
