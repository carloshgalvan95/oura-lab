"""oura-connect: state, PKCE, the callback, and what never leaves the backend."""

from __future__ import annotations

import urllib.parse

from tests.backend.backend_support import (
    APP_RETURN_URI,
    STATE_TTL,
    USER_A,
    USER_B,
    World,
    body_of,
    check,
    event,
)

from oura_lab.backend.identity import Sub
from oura_lab.backend.oura_connect import handler
from oura_lab.backend.oura_oauth import pkce_challenge
from oura_lab.backend.ports import ConsentRecord, UserRecord

CONNECT = "POST /v1/oura/connect"
CALLBACK = "GET /oauth/oura/callback"


def _start(world: World, sub: Sub = USER_A) -> dict[str, list[str]]:
    response = handler(event(CONNECT, sub=sub), world.connect())
    body = check(response, 200, "connect.schema.json")
    return urllib.parse.parse_qs(urllib.parse.urlsplit(body["authorize_url"]).query)


def _finish(world: World, query: dict[str, str]) -> dict[str, object]:
    return handler(event(CALLBACK, sub=None, query=query), world.connect())


def _approve_and_finish(world: World, sub: Sub = USER_A) -> dict[str, object]:
    params = _start(world, sub)
    url = world.oura.authorize_url(
        client_id=params["client_id"][0],
        state=params["state"][0],
        code_challenge=params["code_challenge"][0],
    )
    code = world.oura.approve(url)
    return _finish(world, {"code": code, "state": params["state"][0]})


def _location(response: dict[str, object]) -> str:
    headers = response["headers"]
    assert isinstance(headers, dict)
    return str(headers["location"])


def test_connect_stores_state_and_returns_an_s256_authorize_url() -> None:
    """The URL carries the state and the S256 challenge of the stored verifier."""
    world = World()
    world.consent(USER_A)
    params = _start(world)
    (pending,) = world.table.pending_states()
    assert pending.sub == USER_A
    assert params["state"] == [pending.state]
    assert params["code_challenge"] == [pkce_challenge(pending.code_verifier)]
    assert params["code_challenge_method"] == ["S256"]
    assert params["response_type"] == ["code"]
    assert params["client_id"] == [world.credentials.read().client_id]
    assert params["scope"] == ["daily heartrate"]
    assert pending.expires_at == int(world.clock.now()) + STATE_TTL
    assert len(pending.code_verifier) >= 43
    assert pending.state != pending.code_verifier


def test_pkce_challenge_matches_the_rfc_vector() -> None:
    """RFC 7636 appendix B."""
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert pkce_challenge(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_connect_requires_identity_and_current_consent() -> None:
    """401 without a sub, 403 without current consent, and no state is stored."""
    world = World()
    check(handler(event(CONNECT, sub=None), world.connect()), 401, "error.schema.json")
    denied = handler(event(CONNECT), world.connect())
    assert check(denied, 403, "error.schema.json")["error"] == "no_consent"
    world.table.put_consent(USER_A, ConsentRecord("2025-01", ("daily",), 1))
    check(handler(event(CONNECT), world.connect()), 403, "error.schema.json")
    assert world.table.pending_states() == []


def test_callback_stores_tokens_and_returns_to_the_app() -> None:
    """The pair lands in the vault for the state's user, and the redirect has no secret."""
    world = World()
    world.consent(USER_A)
    response = _approve_and_finish(world)
    assert response["statusCode"] == 302
    assert _location(response) == f"{APP_RETURN_URI}?status=ok"
    stored = world.vault.read(USER_A)
    assert stored is not None
    assert world.table.get_user(USER_A) == UserRecord()
    assert world.table.pending_states() == []
    visible = str(response) + "".join(world.lines)
    for secret in (
        stored.access_token,
        stored.refresh_token,
        world.credentials.read().client_secret,
    ):
        assert secret not in visible


def test_connect_response_holds_no_token_or_secret() -> None:
    """The authorize URL carries the client id, never the client secret or the verifier."""
    world = World()
    world.consent(USER_A)
    response = handler(event(CONNECT), world.connect())
    (pending,) = world.table.pending_states()
    text = str(response["body"])
    assert world.credentials.read().client_secret not in text
    assert pending.code_verifier not in text


def test_reused_state_is_rejected_without_an_exchange() -> None:
    """A second callback with the same state is a 400 and calls Oura no more."""
    world = World()
    world.consent(USER_A)
    params = _start(world)
    url = world.oura.authorize_url(
        client_id=params["client_id"][0],
        state=params["state"][0],
        code_challenge=params["code_challenge"][0],
    )
    code = world.oura.approve(url)
    query = {"code": code, "state": params["state"][0]}
    assert _finish(world, query)["statusCode"] == 302
    assert world.oura.exchanges == 1
    again = _finish(world, query)
    assert again["statusCode"] == 400
    assert world.oura.exchanges == 1


def test_expired_state_is_rejected_without_an_exchange() -> None:
    """After the TTL the callback is a 400 and no token is stored."""
    world = World()
    world.consent(USER_A)
    params = _start(world)
    world.clock.advance(STATE_TTL)
    response = _finish(world, {"code": "synthetic-code-1", "state": params["state"][0]})
    assert response["statusCode"] == 400
    assert world.oura.exchanges == 0
    assert world.vault.read(USER_A) is None


def test_unknown_or_malformed_state_is_a_bare_400() -> None:
    """No detail is returned and Oura is not called."""
    world = World()
    world.consent(USER_A)
    _start(world)
    for query in (
        {"code": "c", "state": "x" * 43},
        {"code": "c", "state": "short"},
        {"code": "c"},
        {"state": "../" + "x" * 40, "code": "c"},
    ):
        response = _finish(world, query)
        assert response["statusCode"] == 400
        assert response["body"] == "bad request"
    assert world.oura.exchanges == 0


def test_a_state_only_ever_writes_tokens_for_its_own_user() -> None:
    """B's state stores B's tokens, even when the callback carries A's identity."""
    world = World()
    world.consent(USER_A)
    world.consent(USER_B)
    params_a = _start(world, USER_A)
    params_b = _start(world, USER_B)
    url_b = world.oura.authorize_url(
        client_id=params_b["client_id"][0],
        state=params_b["state"][0],
        code_challenge=params_b["code_challenge"][0],
    )
    code_b = world.oura.approve(url_b)
    hostile = event(
        CALLBACK,
        sub=USER_A,
        query={"code": code_b, "state": params_b["state"][0], "sub": USER_A},
    )
    assert handler(hostile, world.connect())["statusCode"] == 302
    assert world.vault.read(USER_A) is None
    assert world.vault.read(USER_B) is not None
    assert [pending.sub for pending in world.table.pending_states()] == [USER_A]
    assert params_a["state"] != params_b["state"]


def test_a_code_cannot_be_used_with_another_flows_verifier() -> None:
    """A code issued for B's challenge fails with A's state, and nothing is stored."""
    world = World()
    world.consent(USER_A)
    world.consent(USER_B)
    params_a = _start(world, USER_A)
    params_b = _start(world, USER_B)
    url_b = world.oura.authorize_url(
        client_id=params_b["client_id"][0],
        state=params_b["state"][0],
        code_challenge=params_b["code_challenge"][0],
    )
    code_b = world.oura.approve(url_b)
    response = _finish(world, {"code": code_b, "state": params_a["state"][0]})
    assert _location(response) == f"{APP_RETURN_URI}?status=error"
    assert world.vault.subs() == []


def test_denied_or_rejected_authorization_returns_an_error_to_the_app() -> None:
    """An Oura error, a missing code, or a rejected code redirects with status=error."""
    world = World()
    world.consent(USER_A)
    for query in ({"error": "access_denied"}, {}, {"code": "unknown-code"}):
        params = _start(world)
        response = _finish(world, {"state": params["state"][0], **query})
        assert _location(response) == f"{APP_RETURN_URI}?status=error"
    assert world.vault.read(USER_A) is None
    assert world.oura.exchanges == 1
    assert world.table.pending_states() == []


def test_callback_after_the_user_lost_consent_stores_nothing() -> None:
    """A flow started before a delete cannot recreate tokens."""
    world = World()
    world.consent(USER_A)
    params = _start(world)
    url = world.oura.authorize_url(
        client_id=params["client_id"][0],
        state=params["state"][0],
        code_challenge=params["code_challenge"][0],
    )
    code = world.oura.approve(url)
    world.table.delete_user_items(USER_A)
    response = _finish(world, {"code": code, "state": params["state"][0]})
    assert _location(response) == f"{APP_RETURN_URI}?status=error"
    assert world.oura.exchanges == 0
    assert world.vault.read(USER_A) is None
    assert world.table.get_user(USER_A) is None


def test_reconnect_clears_the_reauth_and_disconnect_flags() -> None:
    """A finished flow marks the user connected again."""
    world = World()
    world.consent(USER_A)
    world.table.put_user(USER_A, UserRecord(True, "error", True, True))
    _approve_and_finish(world)
    assert world.table.get_user(USER_A) == UserRecord(False, "error", True, False)


def test_unknown_route_and_missing_identity_in_connect() -> None:
    """The lambda serves only its two routes."""
    world = World()
    assert body_of(handler(event("GET /v1/status"), world.connect()))["error"] == "not_found"
