"""POST /v1/me/consent: the caller records the current text version and the configured scopes."""

from __future__ import annotations

import base64
import json

import pytest
from tests.backend.backend_support import (
    CONSENT_VERSION,
    OURA_SCOPES,
    USER_A,
    USER_B,
    World,
    body_of,
    check,
    event,
)

from oura_lab.backend import api_read, oura_connect
from oura_lab.backend.ports import ConsentRecord

CONSENT = "POST /v1/me/consent"


def _post(world: World, body: object, sub: object = USER_A) -> dict[str, object]:
    payload = body if isinstance(body, str) else json.dumps(body)
    return oura_connect.handler(event(CONSENT, sub=sub, body=payload), world.connect())


def test_consent_is_recorded_for_the_current_version_and_configured_scopes() -> None:
    """A fresh caller gets a record at the clock time, and the read endpoint agrees."""
    world = World()
    body = check(_post(world, {"text_version": CONSENT_VERSION}), 200, "consent.schema.json")
    assert body["consented"] is True
    assert body["text_version"] == CONSENT_VERSION
    assert body["scopes"] == list(OURA_SCOPES)
    assert world.table.get_consent(USER_A) == ConsentRecord(
        CONSENT_VERSION, OURA_SCOPES, int(world.clock.now())
    )
    read = api_read.handler(event("GET /v1/me/consent"), world.api_read())
    assert body_of(read)["consented"] is True
    assert body_of(read)["scopes"] == list(OURA_SCOPES)


def test_recording_consent_opens_the_connect_gate() -> None:
    """Without the record connect is a 403, and with it connect succeeds."""
    world = World()
    denied = oura_connect.handler(event("POST /v1/oura/connect"), world.connect())
    assert denied["statusCode"] == 403
    _post(world, {"text_version": CONSENT_VERSION})
    allowed = oura_connect.handler(event("POST /v1/oura/connect"), world.connect())
    assert allowed["statusCode"] == 200


def test_repeating_the_request_changes_nothing() -> None:
    """The second call returns the same body and keeps the first acceptance time."""
    world = World()
    first = _post(world, {"text_version": CONSENT_VERSION})
    stored = world.table.get_consent(USER_A)
    world.clock.advance(3600)
    second = _post(world, {"text_version": CONSENT_VERSION})
    assert body_of(second) == body_of(first)
    assert world.table.get_consent(USER_A) == stored


def test_a_mismatched_version_is_rejected_and_stores_nothing() -> None:
    """The caller must have shown the version in force."""
    world = World()
    response = _post(world, {"text_version": "1999-01"})
    assert check(response, 409, "error.schema.json")["error"] == "consent_version_mismatch"
    assert world.table.get_consent(USER_A) is None


def test_a_stale_record_is_replaced_by_the_new_version() -> None:
    """A new text version asks again, and accepting it overwrites the old record."""
    world = World()
    world.consent(USER_A, version="2025-01")
    world.clock.advance(60)
    check(_post(world, {"text_version": CONSENT_VERSION}), 200, "consent.schema.json")
    assert world.table.get_consent(USER_A) == ConsentRecord(
        CONSENT_VERSION, OURA_SCOPES, int(world.clock.now())
    )


def test_a_record_with_other_scopes_is_refreshed() -> None:
    """When the configured scopes changed, the same version is stored again with the new list."""
    world = World()
    world.table.put_consent(USER_A, ConsentRecord(CONSENT_VERSION, ("daily",), 1))
    check(_post(world, {"text_version": CONSENT_VERSION}), 200, "consent.schema.json")
    stored = world.table.get_consent(USER_A)
    assert stored is not None
    assert stored.scopes == OURA_SCOPES


def test_the_caller_cannot_choose_scopes_or_a_user() -> None:
    """Only text_version is read. Scopes and ids in the body are ignored."""
    world = World()
    response = _post(
        world,
        {
            "text_version": CONSENT_VERSION,
            "scopes": ["personal", "email"],
            "sub": str(USER_B),
            "user_id": str(USER_B),
        },
    )
    assert body_of(response)["scopes"] == list(OURA_SCOPES)
    assert world.table.get_consent(USER_A) is not None
    assert world.table.get_consent(USER_B) is None


def test_consent_requires_identity() -> None:
    """No verified sub is a 401 and nothing is stored."""
    world = World()
    response = _post(world, {"text_version": CONSENT_VERSION}, sub=None)
    assert check(response, 401, "error.schema.json")["error"] == "unauthorized"
    assert world.table.get_consent(USER_A) is None


@pytest.mark.parametrize(
    "body",
    [
        "",
        "not json",
        "[]",
        "null",
        '"text"',
        "{}",
        '{"text_version": ""}',
        '{"text_version": 3}',
        '{"text_version": null}',
    ],
)
def test_a_bad_body_is_an_invalid_request(body: str) -> None:
    """Anything but a JSON object with a text_version string is a 400."""
    world = World()
    response = _post(world, body)
    assert check(response, 400, "error.schema.json")["error"] == "invalid_request"
    assert world.table.get_consent(USER_A) is None


def test_a_missing_body_is_an_invalid_request() -> None:
    """An event with no body at all is a 400."""
    world = World()
    response = oura_connect.handler(event(CONSENT), world.connect())
    assert check(response, 400, "error.schema.json")["error"] == "invalid_request"


def test_a_base64_body_is_decoded() -> None:
    """API Gateway may deliver the body base64 encoded."""
    world = World()
    encoded = base64.b64encode(json.dumps({"text_version": CONSENT_VERSION}).encode()).decode()
    request = event(CONSENT, body=encoded)
    request["isBase64Encoded"] = True
    check(oura_connect.handler(request, world.connect()), 200, "consent.schema.json")
    bad = event(CONSENT, body="***")
    bad["isBase64Encoded"] = True
    check(oura_connect.handler(bad, world.connect()), 400, "error.schema.json")


def test_consent_of_one_user_does_not_reach_another() -> None:
    """Recording for A leaves B without consent."""
    world = World()
    _post(world, {"text_version": CONSENT_VERSION}, sub=USER_A)
    denied = oura_connect.handler(event("POST /v1/oura/connect", USER_B), world.connect())
    assert denied["statusCode"] == 403
    assert world.table.get_consent(USER_B) is None


def test_the_request_logs_no_body_and_one_line() -> None:
    """The log line holds the route and status only, never the submitted version."""
    world = World()
    marker = "synthetic-version-marker"
    _post(world, {"text_version": marker})
    (line,) = world.lines
    assert marker not in line
    assert json.loads(line)["route"] == CONSENT
    assert json.loads(line)["status"] == 409
