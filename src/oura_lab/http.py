"""Retrying HTTP client with an injectable transport.

The default transport uses :mod:`urllib`. Tests pass a fake transport and a
fake sleep function so they never touch the network and never really sleep.
"""

from __future__ import annotations

import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from typing import Protocol

logger = logging.getLogger("oura_lab.http")

MAX_ATTEMPTS = 8
BACKOFF_START_SECONDS = 1.0
BACKOFF_CAP_SECONDS = 60.0
EXCERPT_CHARS = 200
TIMEOUT_SECONDS = 60.0


class NetworkError(Exception):
    """The transport failed before an HTTP status was available."""


class RetryError(Exception):
    """The retry budget was spent on a retryable failure.

    Attributes:
        status: The last HTTP status, or None for a network failure.
    """

    def __init__(self, message: str, *, status: int | None) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class ResponseError:
    """A non-success response returned to the caller.

    Attributes:
        status: The HTTP status code.
        excerpt: The first 200 characters of the body.
    """

    status: int
    excerpt: str


@dataclass(frozen=True)
class HttpRequest:
    """One outbound HTTP request."""

    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None = None


@dataclass(frozen=True)
class HttpResponse:
    """One HTTP response from a transport."""

    status: int
    body: bytes
    headers: Mapping[str, str]


@dataclass(frozen=True)
class HttpResult:
    """The outcome of one logical request after retries.

    ``error`` is set for a 4xx response other than 429. Retryable failures
    raise :class:`RetryError` instead of being returned.
    """

    status: int
    body: bytes
    headers: Mapping[str, str]
    error: ResponseError | None


class Transport(Protocol):
    """Sends one HTTP request and returns the response."""

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Send ``request``."""
        ...


class HttpClient:
    """HTTP client that retries 429, 5xx, and network errors.

    Every request gets the configured ``User-Agent``. The client does not log
    URLs, headers, or bodies.
    """

    def __init__(
        self,
        *,
        user_agent: str,
        transport: Transport | None = None,
        sleep: Callable[[float], None] | None = None,
        clock: Callable[[], float] | None = None,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        self._user_agent = user_agent
        self._transport = urllib_transport if transport is None else transport
        self._sleep = time.sleep if sleep is None else sleep
        self._clock = time.time if clock is None else clock
        self._max_attempts = max_attempts

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        params: Mapping[str, str] | None = None,
    ) -> HttpResult:
        """Send one request, retrying when the failure is temporary.

        Args:
            method: The HTTP method.
            url: The URL without the query string added by ``params``.
            headers: Extra headers. ``User-Agent`` is always overwritten.
            body: Optional request body.
            params: Query parameters appended to ``url``.

        Returns:
            The final response. A non-retryable 4xx is returned, not raised.

        Raises:
            RetryError: When 429, 5xx, or a network error persists.
        """
        request = HttpRequest(
            method=method,
            url=_with_query(url, params),
            headers=_with_user_agent(headers, self._user_agent),
            body=body,
        )
        delay = BACKOFF_START_SECONDS
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = self._transport(request)
            except NetworkError:
                if attempt == self._max_attempts:
                    raise RetryError(
                        f"request failed after {attempt} attempts because of a network error",
                        status=None,
                    ) from None
                logger.info("retrying attempt %s after a network error", attempt)
                self._sleep(delay)
                delay = min(delay * 2, BACKOFF_CAP_SECONDS)
                continue
            lowered = {key.lower(): value for key, value in response.headers.items()}
            if response.status == 429 or 500 <= response.status <= 599:
                if attempt == self._max_attempts:
                    raise RetryError(
                        f"request failed after {attempt} attempts with status {response.status}",
                        status=response.status,
                    ) from None
                wait = delay
                if response.status == 429:
                    wait = _retry_after(lowered, delay, self._clock)
                logger.info("retrying attempt %s after status %s", attempt, response.status)
                self._sleep(wait)
                delay = min(delay * 2, BACKOFF_CAP_SECONDS)
                continue
            if response.status >= 400:
                return HttpResult(
                    status=response.status,
                    body=response.body,
                    headers=lowered,
                    error=ResponseError(response.status, _excerpt(response.body)),
                )
            return HttpResult(
                status=response.status,
                body=response.body,
                headers=lowered,
                error=None,
            )
        raise RetryError(
            f"request failed after {self._max_attempts} attempts",
            status=None,
        )


def urllib_transport(request: HttpRequest) -> HttpResponse:
    """Send ``request`` with :mod:`urllib`.

    Args:
        request: The request to send.

    Returns:
        The HTTP response, including error statuses.

    Raises:
        NetworkError: When no HTTP response is available. The message does not
            include the URL.
    """
    outgoing = urllib.request.Request(
        request.url,
        data=request.body,
        headers=dict(request.headers),
        method=request.method,
    )
    try:
        with urllib.request.urlopen(outgoing, timeout=TIMEOUT_SECONDS) as response:
            body = response.read()
            status = int(response.status)
            headers = _header_items(response.headers)
    except urllib.error.HTTPError as exc:
        body = exc.read()
        status = int(exc.code)
        headers = _header_items(exc.headers)
    except urllib.error.URLError:
        raise NetworkError("network error") from None
    return HttpResponse(status=status, body=body, headers=headers)


def _with_user_agent(headers: Mapping[str, str] | None, user_agent: str) -> dict[str, str]:
    merged = {} if headers is None else dict(headers)
    merged["User-Agent"] = user_agent
    return merged


def _with_query(url: str, params: Mapping[str, str] | None) -> str:
    if not params:
        return url
    query = urllib.parse.urlencode(params)
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{query}"


def _excerpt(body: bytes) -> str:
    return body.decode("utf-8", errors="replace")[:EXCERPT_CHARS]


def _retry_after(
    headers: Mapping[str, str],
    fallback: float,
    clock: Callable[[], float],
) -> float:
    raw = headers.get("retry-after")
    if raw is None:
        return fallback
    text = raw.strip()
    if text.isdecimal():
        return float(text)
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        return fallback
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    delay = moment.timestamp() - clock()
    if delay < 0:
        return 0.0
    return delay


def _header_items(headers: object) -> dict[str, str]:
    items = getattr(headers, "items", None)
    if not callable(items):
        return {}
    mapped: dict[str, str] = {}
    for key, value in items():
        if isinstance(key, str) and isinstance(value, str):
            mapped[key] = value
    return mapped
