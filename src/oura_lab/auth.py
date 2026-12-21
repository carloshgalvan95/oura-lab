"""OAuth2 token store and single-use refresh.

Oura refresh tokens are single use. After a refresh, the new pair is written
to disk before the new access token is returned to any caller.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import time
import urllib.parse
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, cast

from oura_lab.http import HttpClient, HttpResult

logger = logging.getLogger("oura_lab.auth")

EXPIRES_SAFETY_SECONDS = 60


class AuthError(Exception):
    """Raised when tokens cannot be read or refreshed."""


@dataclass(frozen=True)
class TokenSet:
    """One access token and its single-use refresh token.

    Token strings are omitted from ``repr``.
    """

    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_at: int
    token_type: str = "Bearer"


class TokenStorage(Protocol):
    """Where a token pair lives: a file here, a secret in the cloud backend."""

    def load(self) -> TokenSet:
        """Return the stored pair or raise ``AuthError``."""
        ...

    def save(self, tokens: TokenSet) -> None:
        """Replace the stored pair."""
        ...


class TokenStore:
    """JSON token file in the data directory.

    ``save`` writes a temporary file in the same directory, fsyncs it, sets
    mode 0600 where the OS supports it, and then replaces the destination.
    """

    def __init__(self, path: Path) -> None:
        self._path = path

    @property
    def path(self) -> Path:
        """Return the token file path."""
        return self._path

    def load(self) -> TokenSet:
        """Load the token pair.

        Returns:
            The stored tokens.

        Raises:
            AuthError: When the file is missing or does not contain the
                required fields.
        """
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise AuthError("token file is missing") from None
        except OSError:
            raise AuthError("token file cannot be read") from None
        try:
            parsed: object = cast(object, json.loads(raw))
        except json.JSONDecodeError:
            raise AuthError("token file is not valid json") from None
        data = _as_dict(parsed, "token file")
        token_type = data.get("token_type", "Bearer")
        if not isinstance(token_type, str) or token_type == "":
            raise AuthError("token file has an invalid token_type")
        return TokenSet(
            access_token=_required_str(data, "access_token", "token file"),
            refresh_token=_required_str(data, "refresh_token", "token file"),
            expires_at=_required_int(data, "expires_at", "token file"),
            token_type=token_type,
        )

    def save(self, tokens: TokenSet) -> None:
        """Atomically replace the token file with ``tokens``.

        Args:
            tokens: The new token pair.

        Raises:
            AuthError: When the data directory cannot be created.
            OSError: When the temporary file cannot be written or replaced.
                The destination is left unchanged when the replacement fails.
        """
        directory = self._path.parent
        try:
            directory.mkdir(parents=True, mode=0o700, exist_ok=True)
        except OSError:
            raise AuthError("data directory cannot be created") from None
        if os.name == "posix":
            os.chmod(directory, 0o700)
        payload = json.dumps(_token_payload(tokens), ensure_ascii=False)
        fd, tmp_name = tempfile.mkstemp(prefix=".tokens.", suffix=".tmp", dir=directory)
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            if os.name == "posix":
                os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self._path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
        if os.name == "posix":
            os.chmod(self._path, 0o600)


class TokenRefresher:
    """Exchange a refresh token for a new pair and store it first."""

    def __init__(
        self,
        store: TokenStorage,
        http: HttpClient,
        *,
        client_id: str,
        client_secret: str,
        token_url: str,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._store = store
        self._http = http
        self._client_id = client_id
        self._client_secret = client_secret
        self._token_url = token_url
        self._clock = time.time if clock is None else clock

    def refresh(self, tokens: TokenSet) -> TokenSet:
        """Refresh ``tokens`` and persist the new pair before returning it.

        Args:
            tokens: The current pair. Its refresh token is sent once.

        Returns:
            The new pair, already stored on disk.

        Raises:
            AuthError: When the token endpoint rejects the refresh or the
                response is incomplete. A failed save leaves the previous file
                in place and does not return the new access token.
        """
        form = urllib.parse.urlencode(
            {
                "grant_type": "refresh_token",
                "refresh_token": tokens.refresh_token,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            }
        )
        result = self._http.request(
            "POST",
            self._token_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            body=form.encode("utf-8"),
        )
        updated = tokens_from_response(result, int(self._clock()))
        # The new access token is not returned until the file replace finishes.
        self._store.save(updated)
        logger.info("refreshed the access token")
        return updated


class AccessTokenProvider:
    """Provide an access token, refreshing only when it is expired."""

    def __init__(
        self,
        store: TokenStorage,
        refresher: TokenRefresher,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._store = store
        self._refresher = refresher
        self._clock = time.time if clock is None else clock

    def access_token(self) -> str:
        """Return a current access token, refreshing first when it is expired.

        Returns:
            The access token. When a refresh was required, the new pair is
            already on disk.
        """
        tokens = self._store.load()
        if tokens.expires_at <= int(self._clock()):
            tokens = self._refresher.refresh(tokens)
        return tokens.access_token

    def force_refresh(self) -> str:
        """Refresh once and return the new access token.

        Returns:
            The new access token, after it has been stored.
        """
        tokens = self._store.load()
        updated = self._refresher.refresh(tokens)
        return updated.access_token


class AuthorizedClient:
    """GET helper that attaches a bearer token.

    A 401 refreshes once and retries once, unless the body mentions a scope
    or says "not authorized access". Those responses are returned so the
    caller can skip the endpoint without burning the single-use refresh token.
    """

    def __init__(self, http: HttpClient, provider: AccessTokenProvider) -> None:
        self._http = http
        self._provider = provider

    def get(self, url: str, params: Mapping[str, str]) -> HttpResult:
        """GET ``url`` with the current access token.

        Args:
            url: The request URL.
            params: Query parameters.

        Returns:
            The HTTP result. A scope-related 401 is not retried.
        """
        token = self._provider.access_token()
        result = self._send(url, params, token)
        if result.status == 401 and not is_scope_denial(result.body):
            refreshed = self._provider.force_refresh()
            result = self._send(url, params, refreshed)
        return result

    def _send(self, url: str, params: Mapping[str, str], token: str) -> HttpResult:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }
        return self._http.request("GET", url, headers=headers, params=params)


def is_scope_denial(body: bytes) -> bool:
    """Return True when a 401 body is a scope or authorization denial.

    Args:
        body: The response body.

    Returns:
        True when the body mentions a scope or "not authorized access".
    """
    text = body.decode("utf-8", errors="replace").casefold()
    return "scope" in text or "not authorized access" in text


def tokens_from_response(result: HttpResult, now: int) -> TokenSet:
    """Parse a token endpoint response into a pair.

    Args:
        result: The result of a refresh or code exchange request.
        now: The current Unix time, to compute ``expires_at``.

    Returns:
        The token pair. ``expires_at`` is 60 seconds before the server expiry.

    Raises:
        AuthError: When the status is not 200 or the body is incomplete.
    """
    if result.error is not None or result.status != 200:
        raise AuthError(f"token refresh failed with status {result.status}")
    try:
        parsed: object = cast(object, json.loads(result.body))
    except json.JSONDecodeError:
        raise AuthError("token refresh returned invalid json") from None
    data = _as_dict(parsed, "token refresh response")
    token_type = data.get("token_type", "Bearer")
    if not isinstance(token_type, str) or token_type == "":
        raise AuthError("token refresh response has an invalid token_type")
    expires_in = _required_int(data, "expires_in", "token refresh response")
    return TokenSet(
        access_token=_required_str(data, "access_token", "token refresh response"),
        refresh_token=_required_str(data, "refresh_token", "token refresh response"),
        expires_at=now + expires_in - EXPIRES_SAFETY_SECONDS,
        token_type=token_type,
    )


def _token_payload(tokens: TokenSet) -> dict[str, object]:
    return {
        "access_token": tokens.access_token,
        "refresh_token": tokens.refresh_token,
        "expires_at": tokens.expires_at,
        "token_type": tokens.token_type,
    }


def _as_dict(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise AuthError(f"{label} was not an object")
    mapped: dict[str, object] = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise AuthError(f"{label} was not an object")
        mapped[key] = item
    return mapped


def _required_str(data: Mapping[str, object], key: str, label: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or value == "":
        raise AuthError(f"{label} is missing {key}")
    return value


def _required_int(data: Mapping[str, object], key: str, label: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise AuthError(f"{label} is missing {key}")
    return value
