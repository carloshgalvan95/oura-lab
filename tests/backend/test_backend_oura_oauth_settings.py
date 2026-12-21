"""The Oura code exchange over the HTTP client, and the settings loader."""

from __future__ import annotations

import json
import urllib.parse
from collections.abc import Mapping

import pytest
from tests.support import FakeAPI

from oura_lab.auth import TokenSet
from oura_lab.backend.memory import FakeClock
from oura_lab.backend.oura_oauth import HttpOuraOAuth, OuraOAuthConfig
from oura_lab.backend.ports import OuraAppCredentials, OuraOAuthError
from oura_lab.backend.settings import (
    DEFAULT_LEASE_TTL_SECONDS,
    DEFAULT_STATE_TTL_SECONDS,
    load_backend_settings,
)
from oura_lab.config import ConfigError
from oura_lab.http import HttpClient, HttpRequest, HttpResponse, NetworkError

CONFIG = OuraOAuthConfig(
    redirect_uri="https://api.example.invalid/oauth/oura/callback",
    scopes=("daily", "heartrate"),
)
CREDENTIALS = OuraAppCredentials("synthetic-client-id", "synthetic-client-secret")


def _oauth(api: FakeAPI, clock: FakeClock) -> HttpOuraOAuth:
    http = HttpClient(user_agent="test", transport=api.transport, sleep=api.sleep, max_attempts=2)
    return HttpOuraOAuth(CONFIG, http, clock)


def test_exchange_posts_the_code_grant_and_parses_the_pair() -> None:
    """The form carries the grant, code, verifier, and redirect, and the pair is parsed."""
    api = FakeAPI()
    api.add(
        lambda request: HttpResponse(
            200,
            json.dumps({"access_token": "a1", "refresh_token": "r1", "expires_in": 3600}).encode(),
            {},
        )
    )
    clock = FakeClock(1000)
    tokens = _oauth(api, clock).exchange_code(CREDENTIALS, code="the-code", code_verifier="the-v")
    assert (tokens.access_token, tokens.refresh_token) == ("a1", "r1")
    assert tokens.expires_at == 1000 + 3600 - 60
    (request,) = api.requests
    assert request.method == "POST"
    form = urllib.parse.parse_qs((request.body or b"").decode())
    assert form["grant_type"] == ["authorization_code"]
    assert form["code"] == ["the-code"]
    assert form["code_verifier"] == ["the-v"]
    assert form["redirect_uri"] == [CONFIG.redirect_uri]
    assert form["client_id"] == [CREDENTIALS.client_id]
    assert form["client_secret"] == [CREDENTIALS.client_secret]


def test_exchange_failures_raise_without_leaking() -> None:
    """A rejection, a bad body, and a network failure all become one plain error."""
    for responder in (
        lambda request: HttpResponse(400, b'{"error":"invalid_grant","code":"the-code"}', {}),
        lambda request: HttpResponse(200, b"not json", {}),
        lambda request: HttpResponse(200, b'{"access_token":"a"}', {}),
    ):
        api = FakeAPI()
        api.add(responder)
        with pytest.raises(OuraOAuthError) as caught:
            _oauth(api, FakeClock()).exchange_code(CREDENTIALS, code="the-code", code_verifier="v")
        assert "the-code" not in str(caught.value)

    def drop(request: HttpRequest) -> HttpResponse | None:
        raise NetworkError("network error")

    api = FakeAPI()
    api.add(drop)
    with pytest.raises(OuraOAuthError):
        _oauth(api, FakeClock()).exchange_code(CREDENTIALS, code="c", code_verifier="v")


def test_authorize_url_and_revoke() -> None:
    """The URL carries S256, and revoke makes no request."""
    api = FakeAPI()
    oauth = _oauth(api, FakeClock())
    url = oauth.authorize_url(client_id="cid", state="s" * 43, code_challenge="chal")
    query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert url.startswith("https://cloud.ouraring.com/oauth/authorize?")
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == ["chal"]
    assert query["redirect_uri"] == [CONFIG.redirect_uri]
    oauth.revoke(TokenSet("a", "r", 1))
    assert api.requests == []


def _env(**overrides: str) -> Mapping[str, str]:
    env = {
        "OURA_LAB_ENV_PREFIX": "oura-lab/dev",
        "OURA_LAB_CONSENT_VERSION": "2026-12",
        "OURA_LAB_LOG_SALT": "synthetic-salt",
        "OURA_LAB_APP_RETURN_URI": "example-app://return",
        "OURA_LAB_OURA_REDIRECT_URI": "https://api.example.invalid/oauth/oura/callback",
        "OURA_LAB_OURA_SCOPES": "daily heartrate",
    }
    env.update(overrides)
    return env


def test_settings_load_with_defaults() -> None:
    """All required values are read, optional TTLs default, and the salt is not in repr."""
    settings = load_backend_settings(_env())
    assert settings.env_prefix == "oura-lab/dev"
    assert settings.oura_scopes == ("daily", "heartrate")
    assert settings.state_ttl_seconds == DEFAULT_STATE_TTL_SECONDS
    assert settings.lease_ttl_seconds == DEFAULT_LEASE_TTL_SECONDS
    assert settings.oura_oauth_config().redirect_uri == settings.oura_redirect_uri
    assert "synthetic-salt" not in repr(settings)
    custom = load_backend_settings(_env(OURA_LAB_STATE_TTL_SECONDS="30"))
    assert custom.state_ttl_seconds == 30


@pytest.mark.parametrize(
    "name",
    [
        "OURA_LAB_ENV_PREFIX",
        "OURA_LAB_CONSENT_VERSION",
        "OURA_LAB_LOG_SALT",
        "OURA_LAB_APP_RETURN_URI",
        "OURA_LAB_OURA_REDIRECT_URI",
        "OURA_LAB_OURA_SCOPES",
    ],
)
def test_missing_setting_is_an_error(name: str) -> None:
    """A missing or blank required value raises and names the variable."""
    env = dict(_env())
    del env[name]
    with pytest.raises(ConfigError, match=name):
        load_backend_settings(env)
    with pytest.raises(ConfigError, match=name):
        load_backend_settings(_env(**{name: "  "}))


@pytest.mark.parametrize(
    "overrides",
    [
        {"OURA_LAB_ENV_PREFIX": "Oura Lab"},
        {"OURA_LAB_APP_RETURN_URI": "no-scheme"},
        {"OURA_LAB_APP_RETURN_URI": "example-app://return?x=1"},
        {"OURA_LAB_STATE_TTL_SECONDS": "0"},
        {"OURA_LAB_LEASE_TTL_SECONDS": "abc"},
    ],
)
def test_invalid_setting_is_an_error(overrides: dict[str, str]) -> None:
    """Bad prefix, return URI, or TTL raise."""
    with pytest.raises(ConfigError):
        load_backend_settings(_env(**overrides))
