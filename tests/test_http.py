"""Retries, the user agent, and error text that cannot leak a secret."""

from __future__ import annotations

import io
import urllib.error
import urllib.request
from email.utils import formatdate
from http.client import HTTPMessage

import pytest
from tests.support import CLIENT_SECRET

from oura_lab.http import (
    EXCERPT_CHARS,
    HttpClient,
    HttpRequest,
    HttpResponse,
    NetworkError,
    RetryError,
    urllib_transport,
)

SECRET_URL = f"https://api.ouraring.com/v2/usercollection/sleep?next_token={CLIENT_SECRET}"


def _client(
    responses: list[HttpResponse | Exception],
    sleeps: list[float],
    *,
    clock: float = 1_700_000_000,
) -> HttpClient:
    pending = list(responses)

    def transport(request: HttpRequest) -> HttpResponse:
        item = pending.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    return HttpClient(
        user_agent="oura-lab/0.0.0",
        transport=transport,
        sleep=sleeps.append,
        clock=lambda: clock,
    )


def test_user_agent_is_set_on_every_request() -> None:
    """The configured user agent replaces any caller-supplied value."""
    seen: list[HttpRequest] = []

    def transport(request: HttpRequest) -> HttpResponse:
        seen.append(request)
        return HttpResponse(200, b"{}", {})

    client = HttpClient(user_agent="oura-lab/0.0.0", transport=transport, sleep=lambda _s: None)
    client.request(
        "GET",
        "https://api.ouraring.com/v2/usercollection/sleep",
        headers={"User-Agent": "other"},
    )
    client.request("POST", "https://api.ouraring.com/oauth/token", body=b"grant_type=refresh_token")
    assert [request.headers["User-Agent"] for request in seen] == [
        "oura-lab/0.0.0",
        "oura-lab/0.0.0",
    ]


def test_retry_after_is_honored() -> None:
    """A 429 waits for Retry-After instead of the backoff."""
    sleeps: list[float] = []
    client = _client(
        [
            HttpResponse(429, b"slow", {"Retry-After": "12"}),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
    )
    result = client.request("GET", SECRET_URL)
    assert result.status == 200
    assert sleeps == [12.0]


def test_retry_after_date_uses_the_clock() -> None:
    """An HTTP-date Retry-After is the delay from the injected clock."""
    now = 1_700_000_000.0
    header = formatdate(now + 15, usegmt=True)
    sleeps: list[float] = []
    client = _client(
        [
            HttpResponse(429, b"slow", {"Retry-After": header}),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
        clock=now,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [15.0]


def test_absent_retry_after_uses_backoff() -> None:
    """A 429 with no Retry-After header uses the backoff delay."""
    sleeps: list[float] = []
    client = _client(
        [HttpResponse(429, b"slow", {}), HttpResponse(200, b"{}", {})],
        sleeps,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [1.0]


def test_past_retry_after_does_not_wait() -> None:
    """A Retry-After date in the past sleeps for zero seconds."""
    now = 1_700_000_000.0
    header = formatdate(now - 30, usegmt=True)
    sleeps: list[float] = []
    client = _client(
        [
            HttpResponse(429, b"slow", {"Retry-After": header}),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
        clock=now,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [0.0]


def test_missing_retry_after_uses_backoff() -> None:
    """A 429 without a usable Retry-After uses the exponential delay."""
    sleeps: list[float] = []
    client = _client(
        [
            HttpResponse(429, b"slow", {"Retry-After": "soon"}),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [1.0]


def test_server_errors_use_exponential_backoff() -> None:
    """5xx responses retry with delays 1 then 2."""
    sleeps: list[float] = []
    client = _client(
        [
            HttpResponse(500, b"no", {}),
            HttpResponse(502, b"no", {}),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [1.0, 2.0]


def test_network_errors_retry_until_success() -> None:
    """Network errors retry and then return the successful response."""
    sleeps: list[float] = []
    client = _client(
        [
            NetworkError("network error"),
            NetworkError("network error"),
            HttpResponse(200, b"{}", {}),
        ],
        sleeps,
    )
    assert client.request("GET", "https://api.ouraring.com/v2/usercollection/sleep").status == 200
    assert sleeps == [1.0, 2.0]


def test_persistent_network_error_raises_without_the_secret() -> None:
    """Eight network failures raise, and the message does not contain the URL."""
    sleeps: list[float] = []
    client = _client([NetworkError("network error") for _ in range(8)], sleeps)
    with pytest.raises(RetryError, match="network error") as caught:
        client.request("GET", SECRET_URL)
    assert caught.value.status is None
    assert CLIENT_SECRET not in str(caught.value)
    assert "api.ouraring.com" not in str(caught.value)
    assert sleeps == [1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 60.0]


def test_persistent_server_error_reports_the_status() -> None:
    """Eight 503 responses raise with that status and no URL."""
    sleeps: list[float] = []
    client = _client([HttpResponse(503, b"down", {}) for _ in range(8)], sleeps)
    with pytest.raises(RetryError, match="status 503") as caught:
        client.request("GET", SECRET_URL)
    assert caught.value.status == 503
    assert CLIENT_SECRET not in str(caught.value)
    assert len(sleeps) == 7


def test_other_client_errors_are_returned() -> None:
    """A 400 is returned once, with the first 200 characters of the body."""
    sleeps: list[float] = []
    body = b"x" * 250
    client = _client([HttpResponse(400, body, {})], sleeps)
    result = client.request("GET", SECRET_URL)
    assert result.status == 400
    assert result.error is not None
    assert result.error.status == 400
    assert result.error.excerpt == "x" * EXCERPT_CHARS
    assert sleeps == []


def test_urllib_transport_reads_a_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """The urllib transport returns the status, body, and request headers."""
    seen: list[urllib.request.Request] = []

    class _Response:
        status = 200
        headers = {"Content-Type": "application/json"}

        def read(self) -> bytes:
            return b"{}"

        def __enter__(self) -> _Response:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def urlopen(request: urllib.request.Request, timeout: float = 0) -> _Response:
        seen.append(request)
        assert timeout == 60.0
        return _Response()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    response = urllib_transport(
        HttpRequest(
            "GET",
            "https://api.ouraring.com/v2/usercollection/sleep",
            {"User-Agent": "oura-lab/0.0.0"},
        )
    )
    assert response.status == 200
    assert response.body == b"{}"
    assert seen[0].get_method() == "GET"
    assert seen[0].get_header("User-agent") == "oura-lab/0.0.0"


def test_urllib_transport_returns_http_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """An HTTP error status is a response, not a raised network error."""
    headers = HTTPMessage()
    headers["Content-Type"] = "text/plain"
    error = urllib.error.HTTPError(
        SECRET_URL,
        404,
        "missing",
        headers,
        io.BytesIO(b"missing page"),
    )

    def urlopen(request: urllib.request.Request, timeout: float = 0) -> object:
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    response = urllib_transport(HttpRequest("GET", SECRET_URL, {}))
    assert response.status == 404
    assert response.body == b"missing page"


def test_urllib_transport_hides_the_url_on_network_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A connection failure does not include the URL in the error."""

    def urlopen(request: urllib.request.Request, timeout: float = 0) -> object:
        raise urllib.error.URLError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(NetworkError, match="network error") as caught:
        urllib_transport(HttpRequest("GET", SECRET_URL, {}))
    assert CLIENT_SECRET not in str(caught.value)
    assert "api.ouraring.com" not in str(caught.value)
