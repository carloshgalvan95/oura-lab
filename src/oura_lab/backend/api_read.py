"""The api-read Lambda: snapshot, status, consent, and one block.

This module has no access to tokens or app credentials. ``ApiReadDeps`` does
not carry a ``TokenVault``, ``AppCredentials``, or ``OuraOAuth``.
"""

from __future__ import annotations

from dataclasses import dataclass

from oura_lab.backend.consent import current_consent
from oura_lab.backend.identity import Event, as_mapping, sub_from_event
from oura_lab.backend.logs import LogConfig, RunLog
from oura_lab.backend.ports import Clock, SnapshotStore, UserRecord, UserTable
from oura_lab.backend.responses import (
    SCHEMA_VERSION,
    Response,
    error_response,
    json_response,
    path_param,
    serve,
)

# A user the table does not know yet has nothing to reconnect, has not synced,
# and has no snapshot to call stale.
DEFAULT_USER = UserRecord(needs_reauth=False, sync_state="idle", stale=False, disconnected=False)


@dataclass(frozen=True)
class ApiReadDeps:
    """Everything api-read may touch. Read access to snapshots and the table only."""

    snapshots: SnapshotStore
    table: UserTable
    clock: Clock
    consent_text_version: str
    log: LogConfig


def handler(event: Event, deps: ApiReadDeps) -> Response:
    """Serve one API Gateway request.

    Args:
        event: HTTP API payload format 2.0 event.
        deps: The ports and settings.

    Returns:
        The HTTP API response.
    """
    routes = {
        "GET /v1/snapshot/latest": lambda e, run: _snapshot(e, run, deps),
        "GET /v1/status": lambda e, run: _status(e, run, deps),
        "GET /v1/me/consent": lambda e, run: _consent(e, run, deps),
        "GET /v1/blocks/{id}": lambda e, run: _block(e, run, deps),
    }
    return serve(event, routes=routes, log=deps.log, clock=deps.clock)


def _snapshot(event: Event, run: RunLog, deps: ApiReadDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    if current_consent(deps.table, sub, deps.consent_text_version) is None:
        return error_response(403, "no_consent")
    snapshot = deps.snapshots.read_latest(sub)
    if snapshot is None:
        return error_response(404, "not_found")
    return json_response(200, snapshot)


def _status(event: Event, run: RunLog, deps: ApiReadDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    record = deps.table.get_user(sub) or DEFAULT_USER
    return json_response(
        200,
        {
            "schema_version": SCHEMA_VERSION,
            "needs_reauth": record.needs_reauth or record.disconnected,
            "sync_state": record.sync_state,
            "stale": record.stale,
        },
    )


def _consent(event: Event, run: RunLog, deps: ApiReadDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    record = current_consent(deps.table, sub, deps.consent_text_version)
    return json_response(
        200,
        {
            "schema_version": SCHEMA_VERSION,
            "consented": record is not None,
            "text_version": deps.consent_text_version,
            "scopes": [] if record is None else list(record.scopes),
        },
    )


def _block(event: Event, run: RunLog, deps: ApiReadDeps) -> Response:
    sub = sub_from_event(event)
    run.set_user(sub)
    if current_consent(deps.table, sub, deps.consent_text_version) is None:
        return error_response(403, "no_consent")
    snapshot = deps.snapshots.read_latest(sub)
    block_id = path_param(event, "id")
    if snapshot is None or block_id is None:
        return error_response(404, "not_found")
    blocks = snapshot.get("blocks")
    for item in blocks if isinstance(blocks, list) else []:
        block = as_mapping(item)
        if block is not None and block.get("id") == block_id:
            return json_response(200, {"schema_version": SCHEMA_VERSION, **block})
    return error_response(404, "not_found")
