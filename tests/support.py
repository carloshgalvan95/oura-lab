"""Shared helpers for synthetic sync tests.

Nothing here is a measurement. Tokens and identifiers are fixed placeholders.
"""

from __future__ import annotations

import json
import urllib.parse
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.config import Settings
from oura_lab.http import HttpRequest, HttpResponse

CLIENT_ID = "synthetic-client-id"
CLIENT_SECRET = "synthetic-client-secret"
ACCESS_TOKEN = "synthetic-access-token"
REFRESH_TOKEN = "synthetic-refresh-token"


def write_tokens(
    path: Path,
    *,
    access_token: str = ACCESS_TOKEN,
    refresh_token: str = REFRESH_TOKEN,
    expires_at: int,
) -> None:
    """Write a token file for a test.

    Args:
        path: Destination path.
        access_token: Placeholder access token.
        refresh_token: Placeholder refresh token.
        expires_at: Unix expiry stored in the file.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": expires_at,
        "token_type": "Bearer",
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def make_settings(
    data_dir: Path,
    *,
    timezone: ZoneInfo | None = None,
    overlap_days: int = 3,
    user_agent: str = "oura-lab/0.0.0",
    include_personal_info: bool = False,
    client_id: str = CLIENT_ID,
    client_secret: str = CLIENT_SECRET,
) -> Settings:
    """Build settings that point at ``data_dir``.

    Args:
        data_dir: Temporary directory for the test.
        timezone: Zone for the run. Defaults to UTC.
        overlap_days: Days before today that an incremental sync also pulls.
        user_agent: Header sent on every request.
        include_personal_info: When true, personal_info is requested.
        client_id: Placeholder client id.
        client_secret: Placeholder client secret.

    Returns:
        A settings instance with synthetic credentials.
    """
    return Settings(
        client_id=client_id,
        client_secret=client_secret,
        data_dir=data_dir,
        timezone=ZoneInfo("UTC") if timezone is None else timezone,
        overlap_days=overlap_days,
        user_agent=user_agent,
        include_personal_info=include_personal_info,
    )


def clock_at(moment: datetime) -> Callable[[], float]:
    """Return a clock frozen at ``moment``.

    Args:
        moment: An aware datetime.

    Returns:
        A zero-argument clock.
    """
    stamp = moment.timestamp()
    return lambda: stamp


def noon_utc(year: int = 2024, month: int = 5, day: int = 10) -> Callable[[], float]:
    """Return a clock at noon UTC on the given date.

    Args:
        year: Year.
        month: Month.
        day: Day.

    Returns:
        A zero-argument clock.
    """
    return clock_at(datetime(year, month, day, 12, tzinfo=UTC))


def json_bytes(payload: object) -> bytes:
    """Encode ``payload`` as UTF-8 JSON.

    Args:
        payload: A JSON value.

    Returns:
        The encoded document.
    """
    return json.dumps(payload, ensure_ascii=False).encode("utf-8")


class FakeAPI:
    """In-memory transport. The first matching handler wins."""

    def __init__(self) -> None:
        self.requests: list[HttpRequest] = []
        self.sleeps: list[float] = []
        self._handlers: list[Callable[[HttpRequest], HttpResponse | None]] = []

    def add(self, handler: Callable[[HttpRequest], HttpResponse | None]) -> None:
        """Register a handler that returns a response or None to pass."""
        self._handlers.append(handler)

    def transport(self, request: HttpRequest) -> HttpResponse:
        """Record ``request`` and return the first handler response."""
        self.requests.append(request)
        for handler in self._handlers:
            result = handler(request)
            if result is not None:
                return result
        return HttpResponse(200, b'{"data":[],"next_token":null}', {})

    def sleep(self, seconds: float) -> None:
        """Record a retry delay instead of sleeping."""
        self.sleeps.append(seconds)

    def by_path(self, suffix: str) -> list[HttpRequest]:
        """Return requests whose path ends with ``suffix``."""
        found: list[HttpRequest] = []
        for request in self.requests:
            if urllib.parse.urlsplit(request.url).path.endswith(suffix):
                found.append(request)
        return found

    def query(self, request: HttpRequest) -> dict[str, str]:
        """Return single-value query parameters for ``request``."""
        parsed = urllib.parse.parse_qs(urllib.parse.urlsplit(request.url).query)
        return {key: values[0] for key, values in parsed.items() if values}
