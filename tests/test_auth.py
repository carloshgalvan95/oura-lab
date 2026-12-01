"""Refresh tokens rotate once and are stored before they are used."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from tests.support import (
    ACCESS_TOKEN,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
    FakeAPI,
    json_bytes,
    write_tokens,
)

from oura_lab.auth import (
    AccessTokenProvider,
    AuthError,
    AuthorizedClient,
    TokenRefresher,
    TokenSet,
    TokenStore,
)
from oura_lab.http import HttpClient, HttpRequest, HttpResponse

NOW = 1_700_000_000


def _store(tmp_path: Path, *, expires_at: int) -> TokenStore:
    path = tmp_path / "tokens.json"
    write_tokens(path, expires_at=expires_at)
    return TokenStore(path)


def _http(api: FakeAPI) -> HttpClient:
    return HttpClient(
        user_agent="oura-lab/0.0.0",
        transport=api.transport,
        sleep=api.sleep,
        clock=lambda: float(NOW),
    )


def _refresher(store: TokenStore, api: FakeAPI) -> TokenRefresher:
    return TokenRefresher(
        store,
        _http(api),
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        token_url="https://api.ouraring.com/oauth/token",
        clock=lambda: float(NOW),
    )


def _issue(sent_refresh: str) -> HttpResponse:
    number = 1 if sent_refresh == REFRESH_TOKEN else 2
    payload = {
        "access_token": f"synthetic-access-token-{number}",
        "refresh_token": f"synthetic-refresh-token-{number}",
        "expires_in": 3600,
        "token_type": "Bearer",
    }
    return HttpResponse(200, json_bytes(payload), {})


def test_new_token_is_on_disk_before_the_next_request(tmp_path: Path) -> None:
    """The rotated pair is stored before any later request uses it."""
    store = _store(tmp_path, expires_at=NOW - 10)
    api = FakeAPI()
    seen: list[dict[str, object]] = []

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            body = urllib_body(request)
            return _issue(body["refresh_token"])
        on_disk = json.loads(store.path.read_text(encoding="utf-8"))
        seen.append(on_disk)
        assert request.headers["Authorization"] == f"Bearer {on_disk['access_token']}"
        assert request.headers["User-Agent"] == "oura-lab/0.0.0"
        return HttpResponse(200, b'{"data":[],"next_token":null}', {})

    api.add(handler)
    http = _http(api)
    refresher = TokenRefresher(
        store,
        http,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        token_url="https://api.ouraring.com/oauth/token",
        clock=lambda: float(NOW),
    )
    provider = AccessTokenProvider(store, refresher, clock=lambda: float(NOW))
    client = AuthorizedClient(http, provider)
    result = client.get("https://api.ouraring.com/v2/usercollection/daily_sleep", {})
    assert result.status == 200
    assert seen[0]["refresh_token"] == "synthetic-refresh-token-1"
    assert seen[0]["access_token"] == "synthetic-access-token-1"
    assert seen[0]["expires_at"] == NOW + 3600 - 60
    assert os.name != "posix" or (store.path.stat().st_mode & 0o777) == 0o600
    token_calls = [request for request in api.requests if request.url.endswith("/oauth/token")]
    assert token_calls[0].headers["User-Agent"] == "oura-lab/0.0.0"
    assert REFRESH_TOKEN not in token_calls[0].headers.get("Authorization", "")


def test_two_refreshes_never_reuse_the_old_token(tmp_path: Path) -> None:
    """The second refresh sends the token returned by the first."""
    store = _store(tmp_path, expires_at=NOW - 1)
    api = FakeAPI()

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            return _issue(urllib_body(request)["refresh_token"])
        return None

    api.add(handler)
    http = _http(api)
    refresher = TokenRefresher(
        store,
        http,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        token_url="https://api.ouraring.com/oauth/token",
        clock=lambda: float(NOW),
    )
    provider = AccessTokenProvider(store, refresher, clock=lambda: float(NOW))
    assert provider.access_token() == "synthetic-access-token-1"
    assert provider.force_refresh() == "synthetic-access-token-2"
    sent = [urllib_body(request)["refresh_token"] for request in api.requests]
    assert sent == [REFRESH_TOKEN, "synthetic-refresh-token-1"]
    on_disk = json.loads(store.path.read_text(encoding="utf-8"))
    assert on_disk["refresh_token"] == "synthetic-refresh-token-2"


def test_failed_replace_leaves_the_original_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed replacement does not truncate the token file or leave a temp file."""
    store = _store(tmp_path, expires_at=NOW)
    original = store.path.read_text(encoding="utf-8")

    def fail_replace(src: str, dst: str) -> None:
        source = Path(src)
        assert source.parent == Path(dst).parent
        assert json.loads(source.read_text(encoding="utf-8"))["refresh_token"] == "new-refresh"
        raise OSError("simulated failure")

    monkeypatch.setattr(os, "replace", fail_replace)
    updated = TokenSet(
        access_token="new-access",
        refresh_token="new-refresh",
        expires_at=NOW + 10,
    )
    with pytest.raises(OSError, match="simulated failure"):
        store.save(updated)
    assert store.path.read_text(encoding="utf-8") == original
    leftovers = [path.name for path in tmp_path.iterdir() if path.name.startswith(".tokens.")]
    assert leftovers == []


def test_save_fsyncs_before_replace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The temporary file is fsynced before it replaces the token file."""
    store = _store(tmp_path, expires_at=NOW)
    calls: list[int] = []
    real_fsync = os.fsync

    def spy_fsync(fd: int) -> None:
        calls.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", spy_fsync)
    store.save(TokenSet(access_token="a", refresh_token="b", expires_at=NOW + 5))
    assert calls


def test_missing_scope_does_not_refresh(tmp_path: Path) -> None:
    """A 401 that reports a missing scope does not call the token endpoint."""
    _assert_no_refresh(tmp_path, b'{"detail":"Missing required scope: daily"}')


def test_insufficient_scope_does_not_refresh(tmp_path: Path) -> None:
    """A 401 that only says insufficient scope does not refresh."""
    _assert_no_refresh(tmp_path, b'{"error":"insufficient scope"}')


def test_not_authorized_access_does_not_refresh(tmp_path: Path) -> None:
    """A 401 that says not authorized access does not burn the refresh token."""
    _assert_no_refresh(tmp_path, b'{"detail":"Not authorized access."}')


@pytest.mark.parametrize(
    "body",
    [
        b'{"detail":"token expired"}',
        b'{"detail":"unauthorized"}',
    ],
)
def test_generic_401_refreshes_once_and_retries(tmp_path: Path, body: bytes) -> None:
    """A 401 that is not a scope denial refreshes once and retries once."""
    store = _store(tmp_path, expires_at=NOW + 3600)
    api = FakeAPI()
    api_calls = {"n": 0}

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            return _issue(urllib_body(request)["refresh_token"])
        if "/daily_sleep" not in request.url:
            return None
        api_calls["n"] += 1
        if api_calls["n"] == 1:
            assert request.headers["Authorization"] == f"Bearer {ACCESS_TOKEN}"
            return HttpResponse(401, body, {})
        on_disk = json.loads(store.path.read_text(encoding="utf-8"))
        assert on_disk["access_token"] == "synthetic-access-token-1"
        assert request.headers["Authorization"] == "Bearer synthetic-access-token-1"
        return HttpResponse(200, b'{"data":[],"next_token":null}', {})

    api.add(handler)
    http = _http(api)
    provider = AccessTokenProvider(
        store,
        TokenRefresher(
            store,
            http,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            token_url="https://api.ouraring.com/oauth/token",
            clock=lambda: float(NOW),
        ),
        clock=lambda: float(NOW),
    )
    result = AuthorizedClient(http, provider).get(
        "https://api.ouraring.com/v2/usercollection/daily_sleep",
        {},
    )
    assert result.status == 200
    token_calls = [request for request in api.requests if request.url.endswith("/oauth/token")]
    assert len(token_calls) == 1
    assert api_calls["n"] == 2


def test_second_401_does_not_refresh_again(tmp_path: Path) -> None:
    """A 401 on the retry does not spend a second refresh token."""
    store = _store(tmp_path, expires_at=NOW + 3600)
    api = FakeAPI()

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            return _issue(urllib_body(request)["refresh_token"])
        if "/daily_sleep" in request.url:
            return HttpResponse(401, b'{"detail":"token expired"}', {})
        return None

    api.add(handler)
    http = _http(api)
    provider = AccessTokenProvider(
        store,
        TokenRefresher(
            store,
            http,
            client_id=CLIENT_ID,
            client_secret=CLIENT_SECRET,
            token_url="https://api.ouraring.com/oauth/token",
            clock=lambda: float(NOW),
        ),
        clock=lambda: float(NOW),
    )
    result = AuthorizedClient(http, provider).get(
        "https://api.ouraring.com/v2/usercollection/daily_sleep",
        {},
    )
    assert result.status == 401
    assert len([request for request in api.requests if request.url.endswith("/oauth/token")]) == 1


def test_unreadable_token_file_and_bad_fields(tmp_path: Path) -> None:
    """A directory, a bad type, and a non-object file fail clearly."""
    directory = tmp_path / "tokens.json"
    directory.mkdir()
    with pytest.raises(AuthError, match="token file cannot be read"):
        TokenStore(directory).load()
    bad_type = tmp_path / "typed.json"
    bad_type.write_text(
        json.dumps(
            {
                "access_token": ACCESS_TOKEN,
                "refresh_token": REFRESH_TOKEN,
                "expires_at": NOW,
                "token_type": "",
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AuthError, match="invalid token_type"):
        TokenStore(bad_type).load()
    missing_expiry = tmp_path / "expiry.json"
    missing_expiry.write_text(
        json.dumps(
            {
                "access_token": ACCESS_TOKEN,
                "refresh_token": REFRESH_TOKEN,
                "expires_at": True,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(AuthError, match="missing expires_at"):
        TokenStore(missing_expiry).load()
    listed = tmp_path / "list.json"
    listed.write_text("[]", encoding="utf-8")
    with pytest.raises(AuthError, match="was not an object"):
        TokenStore(listed).load()


def test_save_fails_when_the_directory_cannot_be_created(tmp_path: Path) -> None:
    """A file blocking the data directory does not create a token file."""
    blocker = tmp_path / "blocked"
    blocker.write_text("x", encoding="utf-8")
    store = TokenStore(blocker / "tokens.json")
    with pytest.raises(AuthError, match="data directory cannot be created"):
        store.save(TokenSet(access_token="a", refresh_token="b", expires_at=NOW))


def test_refresh_rejects_a_bad_payload(tmp_path: Path) -> None:
    """Invalid token responses fail before the token file changes."""
    store = _store(tmp_path, expires_at=NOW - 1)
    original = store.path.read_text(encoding="utf-8")
    api = FakeAPI()

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            return HttpResponse(200, b"not-json", {})
        return None

    api.add(handler)
    with pytest.raises(AuthError, match="invalid json"):
        _refresher(store, api).refresh(store.load())
    assert store.path.read_text(encoding="utf-8") == original


def test_token_errors_do_not_include_secrets(tmp_path: Path) -> None:
    """Auth failures name the problem and not the secret or the token."""
    missing = TokenStore(tmp_path / "absent.json")
    with pytest.raises(AuthError, match="token file is missing") as caught:
        missing.load()
    assert CLIENT_SECRET not in str(caught.value)
    broken = tmp_path / "tokens.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(AuthError, match="token file is not valid json") as caught:
        TokenStore(broken).load()
    assert CLIENT_ID not in str(caught.value)


def test_refresh_failure_does_not_include_the_body(tmp_path: Path) -> None:
    """A rejected refresh reports the status and not the response body."""
    store = _store(tmp_path, expires_at=NOW - 1)
    api = FakeAPI()

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            return HttpResponse(400, json_bytes({"error": CLIENT_SECRET}), {})
        return None

    api.add(handler)
    refresher = _refresher(store, api)
    with pytest.raises(AuthError, match="token refresh failed with status 400") as caught:
        refresher.refresh(store.load())
    assert CLIENT_SECRET not in str(caught.value)
    assert ACCESS_TOKEN not in str(caught.value)


def _assert_no_refresh(tmp_path: Path, body: bytes) -> None:
    store = _store(tmp_path, expires_at=NOW + 3600)
    api = FakeAPI()

    def handler(request: HttpRequest) -> HttpResponse | None:
        if request.url.endswith("/oauth/token"):
            raise AssertionError("refresh was called")
        if "/daily_sleep" in request.url:
            return HttpResponse(401, body, {})
        return None

    api.add(handler)
    http = _http(api)
    provider = AccessTokenProvider(store, _refresher(store, api), clock=lambda: float(NOW))
    result = AuthorizedClient(http, provider).get(
        "https://api.ouraring.com/v2/usercollection/daily_sleep",
        {},
    )
    assert result.status == 401
    assert all(not request.url.endswith("/oauth/token") for request in api.requests)


def urllib_body(request: HttpRequest) -> dict[str, str]:
    """Parse a form body into single values."""
    import urllib.parse

    raw = request.body.decode("utf-8") if request.body is not None else ""
    parsed = urllib.parse.parse_qs(raw)
    return {key: values[0] for key, values in parsed.items() if values}
