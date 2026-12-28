"""The oura-connect Lambda: record consent, start an Oura authorization, and finish it.

``POST /v1/me/consent`` records that the caller accepted the consent text now in
force. ``POST /v1/oura/connect`` is called by a signed-in client. The Oura redirect to
``GET /oauth/oura/callback`` has no token, so the user comes from the stored
``state`` and never from the request.
"""

from __future__ import annotations

import base64
import binascii
import json
import urllib.parse
from dataclasses import dataclass

from oura_lab.backend import keys
from oura_lab.backend.consent import current_consent
from oura_lab.backend.identity import Event, sub_from_event
from oura_lab.backend.logs import LogConfig, RunLog
from oura_lab.backend.oura_oauth import pkce_challenge
from oura_lab.backend.ports import (
    AppCredentials,
    Clock,
    ConsentRecord,
    OAuthState,
    OuraOAuth,
    OuraOAuthError,
    RandomSource,
    TokenVault,
    UserTable,
)
from oura_lab.backend.responses import (
    SCHEMA_VERSION,
    Response,
    bad_request_response,
    error_response,
    json_response,
    query_param,
    redirect_response,
    serve,
)

STATE_BYTES = 32
VERIFIER_BYTES = 48


@dataclass(frozen=True)
class ConnectDeps:
    """Everything oura-connect may touch."""

    table: UserTable
    vault: TokenVault
    credentials: AppCredentials
    oura: OuraOAuth
    clock: Clock
    random: RandomSource
    consent_text_version: str
    oura_scopes: tuple[str, ...]
    app_return_uri: str
    state_ttl_seconds: int
    log: LogConfig


def handler(event: Event, deps: ConnectDeps) -> Response:
    """Serve one API Gateway request.

    Args:
        event: HTTP API payload format 2.0 event.
        deps: The ports and settings.

    Returns:
        The HTTP API response.
    """
    routes = {
        "POST /v1/me/consent": lambda e, run: _consent(e, run, deps),
        "POST /v1/oura/connect": lambda e, run: _connect(e, run, deps),
        "GET /oauth/oura/callback": lambda e, run: _callback(e, run, deps),
    }
    return serve(event, routes=routes, log=deps.log, clock=deps.clock)


def _consent(event: Event, run: RunLog, deps: ConnectDeps) -> Response:
    """Record consent for the current text version and the configured scopes.

    The caller names the version it showed. Only the verified ``sub`` and that
    one body field are read, so the scopes always come from configuration. A
    repeat for the same version and scopes writes nothing and keeps the first
    ``accepted_at``.
    """
    sub = sub_from_event(event)
    run.set_user(sub)
    version = _requested_version(event)
    if version is None:
        return error_response(400, "invalid_request")
    if version != deps.consent_text_version:
        return error_response(409, "consent_version_mismatch")
    record = current_consent(deps.table, sub, deps.consent_text_version)
    if record is None or record.scopes != deps.oura_scopes:
        record = ConsentRecord(
            text_version=deps.consent_text_version,
            scopes=deps.oura_scopes,
            accepted_at=int(deps.clock.now()),
        )
        deps.table.put_consent(sub, record)
    return json_response(
        200,
        {
            "schema_version": SCHEMA_VERSION,
            "consented": True,
            "text_version": record.text_version,
            "scopes": list(record.scopes),
        },
    )


def _requested_version(event: Event) -> str | None:
    """Return the ``text_version`` of a JSON object body, or None when it is not usable."""
    raw = event.get("body")
    if not isinstance(raw, str) or raw == "":
        return None
    if event.get("isBase64Encoded") is True:
        try:
            raw = base64.b64decode(raw, validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return None
    try:
        parsed: object = json.loads(raw)
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    version = parsed.get("text_version")
    return version if isinstance(version, str) and version != "" else None


def _connect(event: Event, run: RunLog, deps: ConnectDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    if current_consent(deps.table, sub, deps.consent_text_version) is None:
        return error_response(403, "no_consent")
    state = deps.random.token(STATE_BYTES)
    verifier = deps.random.token(VERIFIER_BYTES)
    expires_at = int(deps.clock.now()) + deps.state_ttl_seconds
    deps.table.put_oauth_state(
        OAuthState(state=state, sub=sub, code_verifier=verifier, expires_at=expires_at)
    )
    url = deps.oura.authorize_url(
        client_id=deps.credentials.read().client_id,
        state=state,
        code_challenge=pkce_challenge(verifier),
    )
    return json_response(200, {"schema_version": SCHEMA_VERSION, "authorize_url": url})


def _callback(event: Event, run: RunLog, deps: ConnectDeps) -> Response:
    state = query_param(event, "state")
    if state is None or not keys.is_valid_state(state):
        return bad_request_response()
    pending = deps.table.consume_oauth_state(state, deps.clock.now())
    if pending is None:
        return bad_request_response()
    sub = pending.sub
    run.set_user(sub)
    code = query_param(event, "code")
    if code is None or code == "" or query_param(event, "error") is not None:
        return _return_to_app(deps, ok=False)
    # The user may have deleted their data after starting the flow.
    if current_consent(deps.table, sub, deps.consent_text_version) is None:
        return _return_to_app(deps, ok=False)
    try:
        tokens = deps.oura.exchange_code(
            deps.credentials.read(), code=code, code_verifier=pending.code_verifier
        )
    except OuraOAuthError:
        return _return_to_app(deps, ok=False)
    deps.vault.write(sub, tokens)
    deps.table.mark_connected(sub)
    return _return_to_app(deps, ok=True)


def _return_to_app(deps: ConnectDeps, *, ok: bool) -> Response:
    parts = urllib.parse.urlsplit(deps.app_return_uri)
    query = urllib.parse.urlencode({"status": "ok" if ok else "error"})
    return redirect_response(urllib.parse.urlunsplit(parts._replace(query=query)))
